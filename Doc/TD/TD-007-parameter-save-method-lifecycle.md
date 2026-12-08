# TD-007 — CMMT 0x2005 파라미터 저장 메서드 상태 전이

- 상태: **완료**
- 완료일: 2026-12-08
- 등록일: 2026-12-07
- 대상: Soft ESC CMMT 호환 축의 저장 메서드 (F-KR·Copley 공통)
- 관련: [RF-010](../RF/README.md), [TD 목록](README.md)

## 관측 및 원인

사용자 보고: Motion Server 축 3 저장 요청이 약 10초 후 timeout, 후속 요청은 conflict. 읽은 0x2005:01~05는 1/0/1/0/1이었다. 내부 원인을 단정하지 않고 조사했다.

Linux bcfc69a 기준 확인 결과: CmmtAsDescription.write_sdo가 저장 성공 직후 Status=0을 기록한다. F-KR 어댑터의 주기 _od_commands 및 남아 있는 Python 모델에도 Start 에지에서 Status=0/결과=성공을 쓰는 경로가 있다. Start 쓰기를 받을 때마다 저장하여 중복 방지도 없다. 이는 사용자 readback과 일치하는 결함이다.

## 확정 계약

- Ready(0)에서 Selection=1, Control=1 쓰기를 수락하면 Executing(1). 파라미터 사본을 한 번 저장한다.
- 실제 저장 성공: 결과 0/1을 먼저 기록하고 Ended(2). 실패: 실패 결과 및 Error(3). Ended/Error는 자동으로 Ready가 되지 않는다.
- Control=1 반복·유지 또는 Ended/Error에서 새 Start는 재실행하지 않는다.
- Executing 중 Control=0은 SDO Abort 0x08000000으로 거부하며 저장을 취소하지 않는다. 진행 중 Selection 변경도 같은 코드로 거부하여 실행 인자를 유지한다.
- Ended/Error에서 Control=0 쓰기 요청을 받으면 Ready로 초기화한다. 저장된 파일을 삭제하지 않으며 기존 Control 값이 0이어도 요청을 처리한다.
- 실행 중 이전 결과는 완료 근거가 아니다. 클라이언트 timeout/연결 해제는 저장 취소·자동 재시도·메서드 reset을 의미하지 않는다.
- 빠른 저장은 Executing 관측 없이 Ended를 관측할 수 있으나 Ended는 반드시 유지한다.

## 구현 방향

장치 메서드 처리에서 기존 단일 OD에 상태·결과를 반영한다. 어댑터/동작 모델은 저장 완료를 가정해 결과를 쓰지 않는다. 파라미터 사본은 모델 처리 스레드에서 얻고 파일 쓰기만 worker로 실행한다. Worker는 OD/FMU에 접근하지 않는다. 완료는 요청/주기 처리 시 확인하여 결과를 게시한다. 종료 시 시작된 저장은 완료를 기다린 후 저장소 lock을 닫는다.

실제 파일 저장 성공 전에는 Ended를 보고하지 않는다. 디스크 오류는 메서드 Error와 기존 저장 진단으로 보고하고 모델/Slave를 종료시키지 않는다. 기존 저장 스키마·기본값·PDO·운동 상태 전이는 유지한다.

## 검증 항목

- [x] 최초·연속 저장: Ended 유지, Control=0 뒤 Ready 및 다음 저장 성공.
- [x] 저장을 의도적으로 지연하여 Executing 유지·중복 Start 무시·실행 중 reset Abort 및 파일 쓰기 비차단 확인.
- [x] 저장 실패 Error/결과 유지·초기화 후 재시도 성공, 기존 파일 보존.
- [x] Control 값이 이미 0인 terminal 상태에서도 0 쓰기로 초기화.
- [x] 주기 계산/PDO가 terminal 상태를 덮어쓰지 않으며 timeout 뒤 완료도 유지.
- [x] F-KR·Copley 회귀, NIC 없는 실제 CoE 메일박스/Slave gateway/IPC 경로에서 상태와 Abort 응답 확인.
- [x] 물리 EtherCAT + Motion Server API 저장 검증: 2026-12-08 사용자 수동 검증 완료 확인. 원본 API 로그·축별 횟수는 별도 수집하지 않았다.

## 기준

CMMT-AS-...-S1 2026-02o, §3.1.5.1 p129–130, §3.1.5.7 p133. 사용자 제공 계약과 실기 확인(Executing 중 reset Abort 0x08000000)을 따른다. 제조사 표 127의 실패 코드 중 내부 오류 1, 범위 위반 1007, 메모리 부족 2004를 사용할 수 있다. 적용 결과와 실제 시험 범위는 [검증 기록](../Validation/TD-007/validation-20261207.md)에 남긴다.

## 구현 결과 — 2026-12-07

- CmmtAsDescription에서 장치별 ParameterSaveMethod로 저장 요청을 전달한다. 기존 단일 OD를 사용한다. 파일 쓰기는 요청 시점 immutable snapshot에 대해서만 실행한다.
- F-KR 어댑터·남아 있는 Python 동작 모델의 가짜 성공/Ready 기록을 제거했다. 공통 메서드를 통해 Copley도 동일 계약을 적용한다. FMU 동작 계산 및 운전 상태 전이는 변경하지 않는다.
- 실패 결과: 일반 내부 오류 1, 잘못된 선택/범위 1007, 저장 공간 부족(ENOSPC) 2004. 실패 Return value=0. Control=0 초기화 시 Status/Control/결과를 0으로 정리하며 파일은 보존한다. 반복 Start는 성공 응답하되 상태·결과·파일을 변경하지 않는다.
- 원자적 replace 이전 실패 시 기존 파일이 유지된다. replace 이후 디렉터리 fsync 실패는 이미 파일이 교체됐을 수 있으므로 Error가 파일 미변경을 보증하지 않는다. 클라이언트가 자동 재저장하지 않는 원칙을 유지한다.
- 정상 종료는 접수된 저장 완료를 기다린다. 프로세스 강제 종료/정전까지 저장 성공을 보장하지 않는다.
- Docker 전체 회귀: CTest 7, Python 204개 중 203 통과/Windows 전용 1 제외, 추가 CoE/동적 PDO/CPX/혼합 4축 통과. 새 이미지 운영 기동 healthy. .env 및 기존 3축 저장 파일 변경 없이 적용했다.
- 실제 API 시험 전 Motion Server 재연결이 실제 axis 0 파라미터 재조회에서 실패했다. 저장 명령은 아직 보내지 않았으며 제조사 상태 전이 결함의 잔존 증거로 해석하지 않는다. Motion Server 코드는 수정하지 않았다.

## 완료 확인 — 2026-12-08

사용자가 남은 실제 저장 검증을 완료했다고 확인하여 완료 처리했다. 2026-12-07의 자동 시험·이미지 적용 근거와 2026-12-08의 사용자 수동 검증 결과를 구분한다. 전날 기록된 Motion Server 재연결 실패는 당시 시험 차단 이력이며 현재 미완료 항목이 아니다. 이번 완료 판정에서 에이전트가 실제 API를 재실행하거나 새로운 원본 계측 결과를 생성한 것은 아니다.
