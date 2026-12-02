# TD-003 F-KR Fault 유지 검증 — 2026-12-01

- 상태: **완료 / 2026-12-02 사용자 연동 및 Fault Reset 정상 확인 반영**
- 대상: [TD-003](../../TD/TD-003-f-kr-fault-reset-latch.md)
- 기준: Linux main b49fdb8 이후 작업 트리. 앞서 합의한 재연결 준비 책임 관련 문서 변경은 보존했다.

## 수정 범위

- native drive.hpp와 남아 있는 Python 상태 머신에서 기존 Fault Reset 처리 다음에 Fault 유지 분기를 추가했다. 일반 Disable Voltage 조건이 Fault를 해제하지 못하게 한다.
- 정상 상태 전이, 명시적 Reset의 bit7 해석, 모드별 운동 처리, Quick Stop, 위치/원점 참조, 공개 FMI 변수와 EtherCAT OD/PDO는 그대로다.
- AxisFault 런타임의 Reset 상승 에지·reset-low 확인 및 재시작 필요 오류 처리는 변경하지 않았다.
- 동결된 RF-015 Python reference는 과거 증거로 유지한다. 잘못된 Fault 해제를 정답으로 삼지 않으며 비-Fault 전이 비교에 사용한다.

## 코어 및 상태 머신

- 수정 전 코드에 새 native 시험을 적용하면 Fault + Controlword 0 유지 assertion이 실패했다.
- 수정 후 native 직선·회전 각각 UInt16 65,536개 명령을 검사한다. bit7 없는 32,768개 명령은 Fault 유지, bit7 있는 명령은 기존 Reset 결과 Switch On Disabled.
- Python Fault 명령 65,536개 및 비-Fault 5개 상태 × 65,536개 명령을 검사한다. 비-Fault 결과는 동결 기준과 모두 동일.
- Reset 후 준비·Enable, 반복 Disable Voltage에서도 위치/완료 원점 보존, Fault 시 운동 취소·Homing 미완료 취소 확인.
- F-KR 공개 FMU에는 Fault 주입 입력이 없다. Fault 상태 직접 주입은 native 코어 시험이며 공개 FMU 인터페이스를 통한 Fault 재현으로 표현하지 않는다.

## 실행부 및 실제 FMU 회귀

- F-KR 실행부에 드라이브 Fault 보고를 주입한 뒤 Controlword 0/6/7/15/Halt, 비활성화 및 SDO 읽기에서 Fault와 동일 진단 발생 건 유지.
- 명시적 Reset-high/low 확인 뒤 0x0040부터 기존 준비 순서로 복구. 어댑터 Fault는 Reset으로 복구되지만 FMI 실행 실패는 Reset으로 해제되지 않고 restart_required 유지.
- F-KR 드라이브 Fault 보고는 출력 경계에 주입한 시험이다. 실행부·어댑터·FMU 초기화/계산은 실제 경로를 사용하지만 FMU 내부 Fault 발생을 주장하지 않는다.
- 실제 Copley FMU에서 원인 제거 후에도 Controlword 0/6/7/15로 Fault 유지, 명시적 Reset으로 해제됨을 기존 시험에 추가했다.
- 실제 F-KR FMU의 PP/PV/Jog/CSP/Homing/Stop/Disable/Quick Stop/독립성·재생성 비교와 IO/Copley 기존 회귀를 Docker 빌드에서 수행한다.

## 재실행

Linux 저장소 루트에서:

~~~bash
g++ -std=c++17 -O2 -I model_sources/motor_controller/f_kr_cmmt tests/native/test_f_kr_drive.cpp -o /tmp/td003-core
/tmp/td003-core
PYTHONPATH=src:. python3 -m unittest tests.unit.test_f_kr_fault_latch -v
docker compose build simulator
~~~

전체 빌드는 기존 준비된 Docker 입력·의존성을 사용한다. 새 FMU는 빌드 시 source/artifact SHA-256 provenance와 함께 생성되며 FMI metadata 검증을 거친다. 자동 검증 완료 뒤 사용자의 별도 요청으로 새 이미지를 기동했다. 아래 적용 결과를 따른다.

## 최종 자동 검증 결과

- native 코어: 수정 전 새 시험 실패, 수정 후 직선·회전 각각 65,536개 Controlword 및 Reset/준비·위치/원점·Homing 회귀 통과.
- Python: Fault 65,536개 명령 및 비-Fault 327,680개 상태/명령 조합 통과.
- Docker 빌드 전체 성공. CTest 7개, 단위 148개 중 147 통과/Windows PySOEM 1개 제외.
- 실제 FMU F-KR 12개, IO 13개, Copley 8개 통과. 동적 PDO 매핑·저장/복원·IPC 지연/timeout/종료 및 IO 통합 회귀 통과.
- 두 F-KR FMU의 FMI metadata 검증과 provenance 생성 완료. ZIP에 포함된 drive.hpp 해시, 빌드 소스 해시 및 FMU 파일 해시 일치.
- [기계 판독 결과 및 해시](summary-20261201.json).

## 산출물·운영 기동

- Linux model_artifacts/FKrCmmtLinear-linux.fmu와 FKrCmmtRotary-linux.fmu를 새 이미지의 빌드 산출물로 갱신했다. 기존 파일은 build/td003/before-fmus에 보관했다.
- 이미지 ethercat-device-simulator:dev:
  sha256:21ece2e36d4a674771922942e325a53125b167414b3a77fc3787efb36a052b98
- 사용자가 기존 컨테이너를 중지한 후 start.sh로 새 컨테이너 기동. health 정상, 4개 Slave 준비, 축 파라미터 및 PDO 매핑 복원, enp1s0 열기 확인.
- 실행 컨테이너에 포함된 두 F-KR FMU의 SHA-256이 로컬 산출물 및 provenance와 일치한다. 기동 ERROR/Traceback 로그 0건.
- 사용자가 Motion Server의 새 이미지 빌드/재기동을 별도 진행 중이며, Master 연동 시험은 나중에 따로 수행하기로 했다. 이번 기동 확인은 OP/WKC·Servo On·물리 Fault/Reset 시험의 완료를 의미하지 않는다.
- Soft ESC 설정·저장 파라미터는 유지했다. Motion Server 조작·축 이동은 하지 않았다. 새 릴리즈 태그 생성은 별도이며 이번 변경에 포함하지 않는다.

## 후속 사용자 확인 — 2026-12-02

- Motion Server 연동 후 하루 이상 운전 중임을 사용자 확인.
- Fault Reset 구현 정상으로 최종 결론. 전날 상태 미전이는 드라이브 설정 문제였음을 사용자 확인.
- 본 절은 사용자 수동 검증 결과이며 위의 자동 시험 수치나 12월 1일 기동 시점의 측정 범위를 소급 변경하지 않는다. 연동 시험 보류는 해소됐으며 TD-003 완료.
