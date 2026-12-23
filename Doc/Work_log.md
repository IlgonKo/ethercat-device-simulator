# 작업 일지

프로젝트: EtherCAT Device Simulator

작업 결과, 결정 사항 및 후속 항목을 날짜별로 기록한다. 아래 초기 이력은 2026-09-14의 기존 문서·실행 기록을 정리한 것으로, 이번 문서 정리 중 통신 시험을 다시 실행한 것은 아니다.

## 2026-09-14

| 항목 | 작업 및 결과 | 상태 / 후속 |
| --- | --- | --- |
| 실행 구성 | Windows PySOEM/Motion Server와 별도 Linux KickCAT을 물리 케이블로 직결. Linux enp1s0, 관리 SSH는 eno1 사용 | acontis 보류, MockMaster 유지 |
| [RF-001](RF/RF-001-linux-kickcat.md) | KickCAT 고정 revision 빌드, 내부 예제 및 enp1s0 실행·종료 확인. 일반 IPv4/IPv6 주소 차단 제거, SSH NIC 보호 유지 | 완료. 이 시험 자체는 외부 Master 통신 검증이 아님 |
| [RF-002](RF/RF-002-windows-pdo-diagnostic.md) | 0x1C00 정렬을 명시한 테스트 ESI로 Slave 검색·OP 전환·PDO 1,000회 교환, 매회 WKC=3 확인 | 완료. 입력 12 / 출력 3바이트, CMMT 동작 검증은 아님 |
| [RF-002-1](RF/RF-002-1-sdo-diagnostic.md) | SDO 읽기, assignment count 쓰기·원복, PDO 회귀 성공. 복원 실패 경로 단위 검사 3개 통과 | 기본 경로 완료. Abort 오류 경로 제외 |
| [TD-001](TD/TD-001-sdo-abort-response.md) | RO 쓰기 실패를 캡처. CoE 서비스 2, 명령 0x83, Abort 0x06010002 및 PySOEM PacketError 확인 | 공개 자료로 서비스 2는 정상, 명령은 0x80이어야 함을 확인. 수정은 보류 |
| [RF-003](RF/RF-003-cmmt-model-integration.md) | 기존 VirtualOdBridge·OD·가상 서보 연결 범위 및 결정 사항 등록 | 계획 / 미착수 |
| [RF-004](RF/RF-004-motion-server-axis-panel.md) | Motion Server·Axis Panel 실제 통신 및 MockMaster 비교 시나리오 등록 | 계획 / 미착수 |
| 문서 구조 | 기존 docs 문서를 Doc으로 이동. RF 4단계와 SDO 하위 항목, TD-001, 목록 및 작업 일지 구성 | 기존 명령·결과·run ID·캡처 근거 유지, README 링크 갱신 |

### 이번 결정

- SDO Abort 문제는 TD-001에 등록하고 추후 처리한다. 응답 보정 구현은 착수하지 않는다.
- 보정 시 CoE 서비스를 0x03으로 변경하지 않는다. Abort 명령 0x83의 하위 비트를 정규화하는 방향을 검토한다.
- KickCAT upstream 직접 수정보다 래퍼를 선호한다. 구체적인 후킹 방식은 미확정이다.
- RF-001/002와 정상 SDO 경로의 완료를 CMMT 모델·통합·실시간 성능의 완료로 확대하지 않는다.

### 다음 작업

RF-003 구현 전에 CMMT ESI/PDO, C++·Python 연결, OD 단일 기준, 모델 갱신 순서와 시간 기준을 결정한다. TD-001은 재개 결정 후 구현·재캡처·회귀 시험을 수행한다.

## 2026-09-14 — RF-003 구현 및 물리 검증

- 사용자 선택: CMMT-AS 1축 / motion_server_default PDO, 별도 Python 프로세스 + Unix 소켓.
- Linux 기존 Motion Server에 VirtualOdBridge가 없어 Windows commit da0b0a3의 의존 소스를 build 아래 별도 테스트 경로로 준비했다. 두 Motion Server 작업 트리는 수정하지 않았다.
- 프로젝트 자체 C++ 실행 파일과 Python 모델 서비스를 구현했다. 기존 VirtualOdBridge·VirtualCiA402Servo를 직접 import하며 KickCAT upstream은 수정하지 않았다.
- 생성 fixture에서 모델 객체 46개, Rx 24 / Tx 14바이트 및 명시적인 CA 정렬을 연결했다. 모델 OD가 장치 값의 기준이며 C++ 통신 버퍼와 구분한다.
- 초기 Slave 검색 실패는 Master용 수신 함수의 header length 초기화가 원인이었다. 원본 프레임 수신으로 수정했다. PDO mapping 실패는 자동 생성 assignment/mapping의 bit offset 8이 원인이었고 생성 ESI에서 bit offset 16을 명시했다.
- 새 binary capability는 사용자가 설정했고, 수신 경로 수정 후 재빌드 시 다시 설정했다.
- 최종 CMMT run `d1ffde3ad7ec4ba5b9a82dcb49abe0ca`: SDO 쓰기·복원, OP, CiA 402 Enable, Homing, target 10000 / actual 9999, 총 1,026 PDO 교환 WKC=3, SDO/PDO 위치 일치, 정상 정리.
- Board 회귀 run `99315fa2aabd49dea2d789305ef2fd24`: SDO 읽기·쓰기·복원 + PDO 1,000회 통과.
- Windows 단위/모델 테스트 11개 통과. Linux 신규 모델 테스트 8개 통과. Linux 전체 discovery의 기존 Windows 테스트 1개 모듈은 PySOEM 미설치로 import 실패했으며 Windows에서 검증했다.
- 상태: RF-003 기본 1축 경로 완료. 오류 응답 완료 기준은 TD-001에 따라 보류. 고정 PDO 범위이며 remapping·전체 OD·실시간 성능 검증은 미완료.
- 다음: RF-004에서 Motion Server 초기화·PDO 재설정 요구를 먼저 확인한 뒤 Axis Panel 통합 진행. TD-001 보류 유지, MockMaster 유지.

## 2026-09-14 — RF-004 기본 통합 검증

- 기존 Motion Server가 PRE-OP에서 PDO mapping/assignment를 재설정하는 것을 확인했다. simulator에 동일 기본 설정 clear/rewrite/restore를 허용하는 FixedMapping 검증을 추가했다. 임의 재매핑과 PRE-OP 외 변경은 거부한다. Motion Server와 KickCAT upstream은 수정하지 않았다.
- C++ 빌드 및 정상/거부 단위 검증을 마친 뒤 사용자가 새 binary의 NIC capability를 설정했다.
- 테스트 전용 실행 래퍼는 기존 `.env.example`과 명시 환경을 사용한다. 사용자 활성 `.env`를 수정하지 않는다. CMMT-AS 1축, PP/basic, 10 ms, FreeRun/DC off, TCP 15100으로 구성했다.
- 기존 Axis Panel client와 GUI 클래스로 상태·제어권·Enable·Homing·10 mm 이동 및 표시·이동 중 Stop·Fault Reset 명령·Disable을 검증했다. GUI는 숨긴 상태에서 실제 이벤트 루프와 callback을 검사했다.
- 초기 시험의 Homing 실패는 서버가 이미 Enable한 축을 시험에서 토글해 Disable한 것이 원인이었다. 초기 Disable 확인 후 Enable하는 시험 순서로 수정했다. Fault Reset 대기는 GUI가 응답을 먼저 소비한 시험 관측 문제였고 기록용 client 관측을 추가했다. 두 문제 모두 제품 코드를 바꾸지 않고 시험 코드에서 해결했다.
- PySOEM 실통신 run `5068d8c5adde44efb16fa4699c4e6a0a`: 10.000 mm 표시, 이동 중 23.429 mm에서 정지, Fault Reset ok=true, 정상 정리.
- Mock 비교 run `2d2c4de4d67948d79dc86facdc1aac32`: 같은 시나리오 통과, 10.000 mm 표시, 약 20 mm에서 정지. 통신·명령 시점 차이가 있으므로 정지 위치의 정확한 동등성은 요구하지 않았다.
- RF-003 회귀 run `f958abe28ad343089ac2310c4bdf66b5` 통과. Windows Python 테스트 11개 및 C++ mapping 계약 테스트 통과.
- 한 명령으로 Linux 모델/시뮬레이터·Windows 서버·선택적 Panel을 시작하는 수동 런처를 추가했다. 창 없는 2초 시작·종료 run `cca1184ec7ff4816b9c00d1dbf7f8a30`에서 정상 정리를 확인했다.
- 상태: RF-004 기본 통합 경로 완료. Fault Reset은 정상 상태에서의 명령 경로 검증이며 실제 Fault 주입 후 복구는 후속이다. TD-001 보류, MockMaster 유지. Node-RED 시험은 수행하지 않았다.
- 문서와 코드는 Windows/Linux 저장소에 반영한다. 커밋·푸시는 수행하지 않는다.

## 기록 작성 형식

이후 작업은 날짜, 관련 RF/TD, 수행 내용, 검증 근거, 결정 사항, 남은 작업을 함께 기록한다. 상태를 변경할 때 해당 RF/TD 문서와 목록도 갱신한다.


## 2026-09-15 — 수동 CMMT 세션 실행 제한 제거

- `cmmt-session.py` 기본 실행 시간을 무제한으로 변경하고 `--timeout` 옵션(초, 0은 무제한)을 추가했다.
- 자동 CMMT 진단 및 통합 런처는 `--timeout 600`을 명시해 기존 제한을 유지한다.
- 수동 종료는 `stop` 또는 Ctrl+C를 지원하며 모델·시뮬레이터 정리를 수행한다.
- 검증: Python 구문 확인, Linux 실제 시뮬레이터의 기본 세션 stop 종료·Ctrl+C 종료·명시적 2초 timeout 종료 및 자식 프로세스 정리 통과. C++ 재빌드는 수행하지 않았다.


## 2026-09-15 — DT 연동 구조 및 전환 정책 문서화

- 사용자 합의: Motion Server 독립 패키지 유지, 단일 서버·동일 버스의 실제/가상 그룹을 외부 명령·리드백 라우터로 선택한다. NIC 전환·서버 두 개 방식은 현재 채택하지 않는다.
- [ADR-001](Design/ADR-001-system-architecture.md), [ADR-002](Design/ADR-002-mode-switching.md), [ADR-003](Design/ADR-003-model-interface.md)를 추가했다.
- 정지 상태에서 실제→가상 모델 초기화, 가상→실제 현재 상태 수용을 확정했다. 실제 자동 위치 이동과 진행 명령 인계는 하지 않는다.
- Omniverse는 선택된 피드백을 표현하고 장치 계산은 기존 가상축·가상 IO가 담당한다. FMI는 향후 호환 방향이며 상세 사양은 미결정이다.
- [RF 목록](RF/README.md)에 RF-005~008을 미착수로 등록하고 전체 계획과 README를 연결했다. 혼합 버스·서버 그룹 제어는 아직 미검증이며 기존 feasibility 완료와 구분한다.
- 문서만 변경했다. 신규 기능 구현이나 장비 시험은 수행하지 않았다. TD-001 보류 및 MockMaster 유지.

## 2026-09-15 — 양방향 파라미터 동기화·영구 저장 요구 추가

- 사용자 요청에 따라 실제→가상 및 가상→실제 파라미터 동기화와 가상장치 재시작 시 설정 유지 요구를 [ADR-004](Design/ADR-004-parameter-sync-persistence.md)에 등록했다.
- [RF-009](RF/RF-009-parameter-sync.md), [RF-010](RF/RF-010-parameter-persistence.md)을 미착수로 등록했다.
- 배포 기본값·장치별 영구 파라미터·실행 상태를 구분하고 build/임시 폴더 밖에 저장한다. 저장 형식·경로 상세는 미결정이다.
- 기존 서버 공개 API 지원과 초기화 재기입 충돌을 RF-005 확인 항목에 추가했다. 문서만 변경했으며 실제 파라미터 읽기·쓰기 또는 기능 구현은 수행하지 않았다.

## 2026-09-15 — 독립 .env 구성 및 실제·가상 버스 매핑 문서화

- [ADR-005](Design/ADR-005-device-configuration.md) 추가: 설정 문법은 Motion Server와 맞추되 파일·로더 의존을 만들지 않는다. 자동 .env 페어링 옵션은 제외한다.
- 실제 축 Slave 0~4·IO 5, 가상 축 6~10·IO 11 / Simulator 로컬 0~5 예시와 서버 Axis·IO ID·영구 장치 ID의 차이를 기록했다.
- [RF-011](RF/RF-011-device-configuration.md)을 등록하고 RF-005/006 및 계획·문서 목록을 연결했다.
- 문서만 변경했다. 설정 예시는 미구현 규격이며 12 Slave 혼합 통신이나 CPX 모델이 검증됐다는 의미가 아니다.

## 2026-09-15 — Docker 배포 방향 및 Edge NIC 구성 문서화

- [ADR-006](Design/ADR-006-docker-deployment.md)과 [RF-012](RF/RF-012-docker-deployment.md)을 추가했다. Linux Docker Engine에서 KickCAT C++/Python 모델 단일 컨테이너, host 네트워크, 명시적 NIC 선택, 필요한 capability를 기준으로 한다.
- 외부 read-only 설정 파일, 영구 파라미터 볼륨, 임시 Unix 소켓을 구분했다. 시험용 stdin 의존 supervisor 대신 서비스용 시작·종료·실패 관리자를 계획했다.
- Edge NIC 3개 및 별도 Omniverse PC, 실제 체인 마지막에 Simulator 연결하는 배치를 기록했다.
- 링크 및 Windows/Linux 문서 일치를 검증한다. 이번 변경은 문서뿐이며 Docker 빌드·배포·실제 장비 시험은 수행하지 않았다.

## 2026-09-22 — 실제·가상 혼합 환경 정상 동작 보고

- 사용자가 실제 장비와 가상장비 혼합 환경의 정상 동작을 확인했다.
- [RF-005](RF/RF-005-mixed-bus-feasibility.md)에 사용자 확인 근거와 직전 3 Slave 구성 맥락을 기록하고 기본 혼합 동작 확인 상태로 갱신했다.
- 성공 로그·WKC·성능 수치 또는 12 Slave/가상 IO 검증을 새로 확보한 것은 아니다. 그룹 제어·파라미터 API 등의 미완료 항목은 유지한다.

## 2026-09-22 — RF-005 완료 전 점검

- 기존 서버의 축/IO 선택 명령·피드백·파라미터 API를 읽기 전용으로 조사했다. 시작 시 전체 Enable과 단일 축 restart의 전체 Disable 영향을 확인했다.
- Linux CMMT 세션의 프로세스·준비 로그·버전을 확인하고 [RF-005](RF/RF-005-mixed-bus-feasibility.md)에 근거와 잔여 확인을 기록했다. 준비 로그를 OP/WKC 검증으로 취급하지 않았다.
- 장비 명령·재시작·코드 변경은 수행하지 않았으며 RF-005 완료 상태는 보류했다.

## 2026-09-22 — RF-005 선택 제어·IO 읽기 사용자 확인

- 사용자가 실제/가상 축 양방향 선택 제어 시 비선택 축 유지와 실제 CPX IO 입력 읽기를 확인했다.
- [RF-005](RF/RF-005-mixed-bus-feasibility.md)에 사용자 확인 근거를 추가했다. 성공 세션 WKC·시험 시간·주기 등 기록은 미확보 상태를 유지한다. 장비 시험이나 제품 코드 변경은 수행하지 않았다.

## 2026-09-22 — RF-005 5분 관측 및 기본 범위 완료

- 실행 중인 서버에 제어권 없는 읽기 전용 TCP 관측을 수행했다. 설정 8 ms, 300.043초, WKC 표본 298회 모두 9/9, 피드백 5,358개 모두 유효했다.
- [관측 보고서](RF/RF-005-observation-20260922.md)에 시간·원본 위치·표본 관측 한계를 기록했다. 사용자 동작 확인과 합쳐 기본 3 Slave 타당성 범위를 완료 처리하고 다장치·영구 저장·전체 주기 성능은 후속으로 구분했다.
- 제품 코드·장비 설정 변경 및 동작 명령은 없었다. 관측 연결만 종료했으며 서버·시뮬레이터는 종료하지 않았다.

## 2026-09-22 — RF-005 완료 기준 및 이관 정리

- [RF-005](RF/RF-005-mixed-bus-feasibility.md)를 최종 완료 범위·근거 중심으로 정리하고 과거 완료 보류 문구의 혼동을 제거했다.
- 미체크 제품화/확장 항목은 RF-006/007/009/010/011/012로 명시적으로 이관하고 수신 문서에도 기록했다. 전체 주기 성능 계측은 번호 미부여 후속으로 남겼다.
- 추가 장비 시험이나 코드 변경은 수행하지 않았다. 기본 3 Slave 완료 판정과 표본 관측 한계는 유지한다.

## 2026-09-22 — Simulator JSON 구성 채택

- 사용자 결정에 따라 기존 동일 .env 문법 채택을 대체하고 [ADR-005](Design/ADR-005-device-configuration.md)를 JSON 단일 형식으로 갱신했다. 과거 작업 일지의 .env 기록은 결정 이력으로 유지한다.
- ADR-001/006, RF-011/012, 문서 목록·전체 계획을 일치시켰다. 장치 배열 순서·영구 ID·독립 패키지·별도 파라미터 저장 원칙을 기록했다.
- 상세 JSON 예시는 초안임을 명시했다. 이번 작업은 문서 변경이며 설정 로더·Docker·장치 코드는 변경하지 않았다.

## 2026-09-22 — JSON slave_index 명시 결정

- 사용자 합의에 따라 ADR-005 예시에 slave_index를 추가하고 RF-011·전체 계획을 수정했다. 배열 순서 기반 초안은 대체한다.
- 0부터 연속인 필수 정수로 검증하고 해당 값 순으로 생성한다. 영구 id와 전체 버스 번호는 구분한다. 상세 JSON의 나머지 제안 필드는 아직 확정 전이다.
- 문서만 변경했으며 코드나 실행 중 장비에는 변경이 없다.

## 2026-09-22 — 가상축 범위 확정 및 IO 보류

- 사용자 요청에 따라 RF-011을 가상축으로 제한하고 [RF-013](RF/RF-013-virtual-io.md)에 IO/IO-Link 관련 논의를 Pending으로 등록했다. 센서별 ID·저장소 제안은 확정하지 않았다.
- ADR-005·ADR-004에 최근 축 JSON 및 parameter_set 저장 공간 규칙을 반영했다. initial preset·별도 스케일은 현 계약에서 제외하고 쓰기/저장을 분리했다.
- 실제 CPX 혼합 시험 이력과 장기 IO 목표는 유지한다. 문서만 변경했으며 IO 또는 축 코드를 구현하지 않았다.

## 2026-09-22 — RF-014 동적 PDO 매핑 등록

- 사용자 요청에 따라 [RF-014](RF/RF-014-dynamic-pdo-mapping.md)를 계획/미착수로 등록했다.
- 유효한 재매핑의 배치 갱신·OP/PDO 검증과 잘못된 요청의 정상 Abort를 분리해 완료 기준에 명시했다. RF-004 및 TD-001에 역참조를 추가했다.
- 문서만 변경했다. 매핑 코드·JSON 스키마·장비 상태는 변경하지 않았다.

## 2026-09-22 — RF-011 4축 검증 목표 및 회전축 점검

- 사용자 요청으로 CMMT-AS 검증 목표를 2축에서 4축으로 변경했다.
- 회전축 기본 OD·공통 계산·wrap 미지원 및 PV 위치 한계 초과 시 계속 이동하는 현재 동작을 오프라인으로 확인해 RF-011에 기록했다. 실제 장비 명령 및 모델 코드 변경은 없었다.

## 2026-09-22 — 회전축 위치 제한 설명 정정

- [RF-011](RF/RF-011-device-configuration.md)에 181° 목표 거부는 변경 가능한 Position_limit 기본값에 따른 결과이며 모델 고유 한계가 아님을 명시했다.
- 공통 수치 계산과 OD 단위/스케일을 구분하고, PP/CSP 목표 검사·PV 자동 정지 부재·Jog 감속·공통 상태 표시의 코드상 차이를 기록했다. 실제 CMMT 사양과의 일치는 미확인이다.
- 문서만 변경했으며 모델 코드·파라미터·실제 장비 상태는 변경하지 않았다.

## 2026-09-22 — RF-011 확정 계약 및 4축 초기 구현

- 합의한 linear 2축/rotary 2축, PDO 필드 제거, --config, storage.directory 상대 경로, 시작 시 검증·구성, 마지막 저장 파라미터 복원 및 운전 상태 초기화를 ADR-005/RF-011에 반영했다.
- 모델 위치 제한/회전 경로 개선은 RF-015로 분리했다. 기존 모델 동작은 변경하지 않았다.
- JSON 로더, 축별 Python 모델/OD/PDO와 C++ 다중 ESC·IPC 라우팅, RF-010 기본 저장/복원을 구현했다. 실제 CMMT 오류 응답 TD-001 및 임의 PDO RF-014 범위는 유지했다.
- Python 회귀/4축 모드·저장 검증, Linux 빌드·C++ 메모리 내 4 ESC 라우팅, C++/Python 4축 계약 검증을 수행했다. Linux 전체 Python discovery는 Windows 진단 테스트의 pysoem 미설치로 실패했으며 변경 관련 테스트를 별도로 통과했다.
- 검증 바이너리는 build/rf011에 분리했다. 기존 실행 세션/물리 장비/서버 설정을 변경하지 않았고 물리 4축 시험은 미수행이다. 모델 소스의 독립 패키지 분리 및 RF-010 전체 완료 기준은 남아 있다.

## 2026-09-22 — 수동 세션 run-id 재사용 수정

- 같은 run-id의 로그 폴더가 남아 있으면 FileExistsError로 종료되던 문제를 수정했다. 폴더 생성 시 충돌하면 숫자 접미사로 새 폴더를 예약하고 실제 경로를 출력한다.
- 이전 로그·파라미터는 덮어쓰지 않는다. 실행 중 NIC 소유권 및 세션 잠금 검사는 유지한다. 폴더 생성만 임시 경로에서 검증하며 실제 Simulator를 시작하지 않았다.

## 2026-09-22 — 사용자 4축 수동 동작 시험 완료 보고

- four-axes.json 수동 실행 안내 후 사용자가 동작 테스트 완료를 보고했다. RF-011에 사용자 확인 근거로 기록했다.
- 세부 축/모드별 결과, WKC·시간·주기, 저장 후 재시작 복원은 별도 확인 대상으로 유지한다. 코드·장비 상태를 변경하거나 RF 전체를 완료 처리하지 않았다.

## 2026-09-22 — Simulator 2축/4축 프레임·IPC 계측

- 선택적 --timing과 별도 build/timing 바이너리를 추가했다. 수신→응답, 응답 후 모델 처리, 축별 cycle/idle/SDO IPC, 로그 출력 비용을 1초마다 집계한다. 기존 IPC 순차 처리 구조는 유지했다.
- 사용자 NIC 권한 설정·기존 서비스 종료 확인 후, 기존 실제 축/IO를 포함해 각 120초 관측했다. 이동 명령이나 저장 명령은 보내지 않았으며 기존 Master 시작 절차는 실행됐다.
- 2축 PDO 처리 평균/최대 2.489/5.879 ms, Fault 없음. 4축 5.411/11.509 ms, 8 ms 초과 16회와 BUS_PROCESS_DATA_INCOMPLETE 재현. BUS_CONNECTION_LOST는 두 시험에서 없었다.
- 최초 Fault 창에는 PDO 처리 8 ms 초과가 없고 수신 간격 16.823 ms가 관측되어 단일 원인으로 확정하지 않는다. 자세한 시간·계측 범위·원본은 [RF-011 계측 보고서](Validation/RF-011/RF-011-timing-20260922.md)에 기록했다.
- 테스트용 Master/Simulator는 정상 종료했다. Motion Server 소스·사용자 .env·Linux에서 수정한 기존 2축 JSON은 변경하지 않았다. 계측용 설정과 테스트 로그는 별도 보관했다.

## 2026-09-22 — Python 모델/변환/JSON/응답 시간 분리

- --timing에서 Python 경과/스레드 CPU 계측을 추가하고 wire 형식·모델 동작은 유지했다. PDO 응답 일치 테스트를 포함해 모델 서비스 테스트 9개 통과.
- 2축 120초, 4축은 약 103초에 연결 상실로 관측 종료. 모델 계산 비중은 IPC 왕복 대비 89.90%/90.46%였다.
- 모든 물리 시험 종료 후 오프라인 cProfile로 OD role 전체 검색 병목(7,400개, 주기당 4회, 모델 누적 시간 약 97.57%)을 확인했다. 최적화는 적용하지 않았다.
- [Python 세부 계측](Validation/RF-011/RF-011-python-timing-20260922.md)과 원본 로그·프로파일을 보관했다. 테스트용 프로세스는 정상 종료했으며 기존 사용자 설정은 유지했다.

## 2026-09-22 — 문서 및 구현 커밋 정리

- README·RF 목록·전체 계획을 현재 구현 및 측정 결과와 일치시켰다. RF-005 기본 혼합 검증 완료와 RF-011 4축 안정성 개선 필요 상태를 구분했다.
- 독립 JSON·다중 가상축·영구 파라미터·C++/Python 계측 구현과 테스트, 설계/RF/TD 문서를 함께 버전 관리한다. OD role 조회 최적화와 묶음 IPC는 아직 구현하지 않았다.
- 원격 main의 기존 KickCAT 서브모듈 및 Acontis 자료를 보존했다. 실행 로그·빌드 결과·모델 소스 복사본·사용자 영구 상태는 커밋 대상에서 제외한다.
- 커밋 전 회귀 검증: Windows Python 테스트 28개, Linux C++ 테스트 2개 통과.

## 2026-10-20 — OD role 조회 최적화 및 2축/4축 재검증

- Simulator 각 OD에 초기 role 인덱스를 설치하고 define/overlay 시 무효화, 다음 조회 시 재구성한다. 값 캐시·외부 모델 소스 수정·IPC 묶음 처리는 하지 않았다.
- Windows Python 33개, Linux 관련 30개 통과. 사용자 설정과 테스트 fixture를 분리했다.
- 사용자 정지 확인 후 8 ms/120초 물리 비교: 2축 WKC 12/12, 4축 18/18, 각 120표본 모두 정상·Fault/invalid feedback 없음. PDO 처리 평균 0.223/0.395 ms, 최대 0.596/0.853 ms.
- 오프라인 2,000회 비교: 모델 평균 1.1498→0.00717 ms, 최종 OD 값 동일. 상세 근거는 [OD 조회 최적화 보고서](Validation/RF-011/RF-011-role-index-20261020.md) 및 [집계 JSON](Validation/RF-011/RF-011-role-index-20261020.json)에 기록했다.
- 테스트 프로세스 정상 종료. 사용자 .env·Linux의 2축 구성·영구 파라미터 파일은 변경하지 않았다. 장시간·이동 부하 검증은 남아 있다.

## 2026-10-26 — 4축 동작 정상 확인 및 최적화 변경 버전 관리

- 사용자가 최적화 후 4축 동작 테스트 정상을 확인했다. RF-011·RF 목록·최적화 보고서·README·전체 계획에 반영했다.
- 수동 시험을 10월 20일의 8 ms/120초 자동 계측과 구분하며, 보고되지 않은 시험 시간·운전 모드·동시 이동 범위·WKC 수치를 추정하지 않는다. RF-011 전체 완료 처리는 하지 않았다.
- OD role 인덱스 구현, 회귀 테스트, 테스트 전용 4축 fixture, 오프라인 벤치마크와 계측 보고서를 함께 커밋 대상으로 정리했다. 빌드/원본 로그/영구 상태는 제외한다.
- 커밋 전 재검증: Windows Python 테스트 33개 통과, 문서 내부 링크 및 diff 공백 검사 통과.

## 2026-10-26 — FMI 실행 구조 및 모델 장애 격리 결정

- 사용자 합의로 Co-Simulation을 채택했다. KickCAT Slave와 Model Host를 별도 프로세스로 유지하고 어댑터는 재사용 라이브러리, FMU는 Host 내부에서 로드하는 라이브러리로 정의했다. 별도 FMU Runner와 추가 IPC는 초기 범위에서 제외한다.
- 모델 코드·어댑터·FMU 충돌 또는 응답 중단에도 Slave 프로세스를 유지하는 것이 목적이다. IPC 시간 제한, 오래된 피드백의 정상 표시 금지, 장애 노출 및 명시적 복구·자동 운전 재개 금지를 설계 원칙으로 기록했다. 구체적 오류 코드·timeout·복구 계약과 구현은 후속이다.
- ADR-003에 책임 경계, CiA402 상태 머신 중복 실행 금지, SDO 적용 결과 반영 및 기존 자체 모델의 대체 경로를 기록했다. ADR-001·ADR-006·전체 계획·README에 연결했다. 단일 컨테이너와 Motion Server 독립 패키지 원칙은 유지한다.
- 앞선 CopleyDriveSim Linux 단독 검증(원본 자체 검사 14개, Python FMI 호출 4인스턴스·8 ms 계산 간격·PP 이동·Fault 입력/복구)을 ADR-003에 기록했다. 실제 EtherCAT 연동·실시간 성능·Host 장애 격리 검증으로 확대 해석하지 않는다.
- 이번 변경은 문서만 수정했으며 통합 코드나 실행 중인 장비·프로세스는 변경하지 않았다.

## 2026-10-26 — Docker 및 .env 기반 실행 초기 구현

- FMU 도입 전에 실행 구조부터 정리하라는 요청에 따라 compose.yaml, Dockerfile, .env.example 및 비대화형 docker/service.py를 추가했다. 기존 수동/진단 런처는 유지한다.
- 실행 설정은 .env, 장치 정의는 JSON, 영구 파라미터는 /state/parameters로 분리했다. NIC와 저장 경로는 Docker 실행에서만 원본 JSON을 수정하지 않고 유효 구성에 반영한다.
- 기존 Linux 바이너리와 모델 스냅샷을 이미지에 포함해 실행 중 Motion Server 체크아웃 마운트를 제거했다. 소스 빌드 및 모델 패키지 독립 배포 완료로 해석하지 않는다.
- Edge-ubuntu에서 이미지 빌드·NIC 없는 4축 초기화, 물리 버스와 분리된 네트워크에서 4축 Slave 시작·healthcheck·점유 NIC 거부·docker stop 종료 코드 0, 관리 NIC 거부를 확인했다. 실제 enp1s0 시작·정상 종료도 관측했으나 Master/PDO/WKC 시험은 하지 않았다. 테스트 컨테이너는 종료·제거했다.
- 설정 및 healthcheck 관련 단위 테스트 5개 통과. 기존 장치 JSON·영구 파라미터는 보존하고 별도 build/docker-validation 저장소에서 시험했다.
- ADR-003의 모델 장애 격리는 부분 설계 상태다. 실행 관리자는 모델 종료만으로 살아 있는 Slave를 즉시 종료하지 않지만 기존 C++는 IPC 오류 시 종료한다. 완전한 Slave 유지·Fault/AL 노출·명시적 복구와 물리 회귀는 RF-012 후속으로 기록했다. 커밋·푸시는 하지 않았다.

## 2026-10-26 — Motion Server와 환경 변수 명명 규칙 통일

- Motion Server의 .env/.env.example 및 Compose를 확인했다. 일반 설정의 MOTION_SERVER_*와 구현별 PYSOEM_* 구분을 따라 Simulator 일반 설정은 DEVICE_SIMULATOR_*, EtherCAT NIC는 KICKCAT_INTERFACE로 변경했다. 계측 이름은 DEVICE_SIMULATOR_CYCLE_STATS_LOGS로 맞췄다.
- 예제·Compose·Dockerfile·서비스 코드·테스트·문서를 함께 변경했다. Linux의 기존 .env는 값과 사용자 경로를 보존하면서 키만 이관하고 이전 파일을 build/env-before-device-names.env에 백업했다. 파일명은 .env/.env.example을 유지한다.
- 단위 테스트 5개, Compose 구성 검사, Linux 이미지 재빌드 및 NIC를 열지 않는 모델 초기화 검증을 통과했다. 실행 중 서비스 재시작이나 물리 통신 시험은 하지 않았다. Motion Server 파일은 수정하지 않았다.

## 2026-10-26 — 장치 구성까지 .env 단일 설정으로 통합

- 사용자 요청으로 JSON 장치 구성과 DEVICE_SIMULATOR_CONFIG_FILE을 제거했다. DEVICE_SIMULATOR_BUS의 명시적 Slave 번호와 AXIS_<번호>_ID/MODEL/MODE/PARAMETER_SET을 도입했다. 예제 4축은 linear 2축·rotary 2축이다.
- Compose env_file로 모든 장치 설정을 전달하고 모델 서비스가 환경 변수에서 직접 구성 객체를 만든다. 임시 구성 JSON도 제거했다. native 런처/검증 도구는 --env-file로 전환했다. 파라미터 저장 및 KickCAT 내부 JSON은 유지한다.
- Linux에서 설정·다중 축·저장/복원 22개 및 서비스 검사 4개 통과. 환경 변수만으로 이미지 빌드·4축 초기화 통과. 잘못된 .env와 미지원 JSON은 자동 fallback하지 않는다.
- Linux 기존 .env가 가리키던 사용자 JSON을 읽어 현재 2축의 ID·모드·저장 공간과 실행 설정값을 보존해 이관했다. 이관 후 2축 모델 초기화도 NIC 접근 없이 통과했다. 이전 .env는 build/env-before-all-settings.env에 백업했다. 사용자 영구 파라미터는 변경하지 않았다.
- ADR-005·ADR-006·RF-011·RF-012·README·계획과 목록을 갱신했다. 기존 JSON 예제는 .env 예제로 교체했다. 물리 통신 재시험·서비스 재시작 및 커밋·푸시는 하지 않았다.

## 2026-10-26 — 축 설정을 Motion Server 방식의 목록으로 구조화

- 사용자 요청으로 DEVICE_SIMULATOR_MANAGEMENT_INTERFACE와 해당 시작 검사를 제거했다. 기본 경로/캐리어/점유 NIC 확인은 유지한다.
- Motion Server의 device/cmmt/.env.example을 참조해 축별 반복 키를 DEVICE_SIMULATOR_AXIS_IDS/MODELS/MODES/PARAMETER_SETS의 번호:값 목록으로 교체했다. BUS와 각 목록의 번호 집합 일치·중복·누락 검사를 추가했다.
- Linux의 기존 2축 구성 객체가 변경 전후 동일함을 확인하고 .env를 이관했다. 이전 파일은 build/env-before-structured-axes.env에 백업했다. 예제·Compose·로더·서비스·테스트·문서를 함께 갱신했다.
- Linux 모델 포함 22개 및 서비스 3개 테스트 통과. 이미지 재빌드와 NIC 없는 환경 설정 초기화 검증을 수행했다. 실행 중 서비스 재시작·물리 통신 시험·커밋·푸시는 하지 않았다.

## 2026-10-26 — 저장 경로를 ./state로 통일

- Linux .env, .env.example 및 Compose 기본값을 ./state로 변경했다. 기존 4개 파라미터 파일은 이미 state/parameters에 있었고 state/docker는 존재하지 않아 이동/덮어쓰기는 하지 않았다.
- 기존 설정·파라미터를 build/state-path-change-20261026T063744에 백업했다. 일반 사용자 소유 저장값을 읽기 위한 컨테이너 DAC_OVERRIDE를 추가해 소유권·파일 모드는 유지했다.
- 새 경로에서 NIC 없는 2축 모델 초기화·파라미터 복원을 통과했고 모든 파라미터 파일의 SHA-256이 변경 전과 같음을 확인했다. 서비스 자동 시작 및 커밋·푸시는 하지 않았다.

## 2026-10-26 — parameters 하위 폴더 제거

- 사용자 요청으로 STATE_DIR 자체를 파라미터 저장 루트로 변경했다. Linux의 기존 axis-0~3.json 및 저장소 잠금 파일을 state/parameters에서 state로 이동하고 빈 parameters 폴더를 삭제했다.
- 원본은 build/flatten-state-20261026T064113에 백업했다. 최초 이동 시 root 소유 서비스 잠금 파일 권한 때문에 이동이 실패했다. 이후 검증 중 루트에 생성된 임시 기본값 파일은 별도 백업하고 기존 parameters의 원본을 최종 위치에 이동했다.
- 최종 state/axis-0~3.json 모두 이전 백업과 SHA-256이 같음을 확인했다. Docker 이미지 재빌드 및 최종 경로의 2축 모델 초기화·복원 통과. parameters 폴더가 재생성되지 않음을 확인했다.

## 2026-10-26 — Docker 운영 스크립트 추가 및 이전 런처 정리

- Motion Server scripts/host/start.sh [--build], stop.sh를 참조해 scripts/docker의 start/stop/build/validate/status/logs와 공통 설정·환경 정규화 진입점을 추가했다. start는 빌드 성공 후 컨테이너를 재생성하고 healthcheck를 기다리며 실패 시 로그와 오류 코드를 반환한다.
- native CMMT/Board 런처와 이에 의존하는 Windows 진단·통합 런처 11개를 삭제했다. 빌드 산출물 생성, 모델 스냅샷 내보내기, 오프라인 검증/성능 분석 및 SDO 복원 테스트 라이브러리는 유지한다. 상세 판단은 scripts/README.md에 기록했다.
- Linux에도 동일하게 배포하고 삭제 파일은 build/removed-native-scripts-*에 백업했다. 사용자 .env의 여러 줄 구성을 지원하며 PARAMETER_SETS 첫 줄에 누락된 역슬래시만 보완했다. 값 변경 없이 이전 파일을 build/env-before-script-normalization.env에 백업했다.
- Linux에서 셸 구문 검사, 가짜 Docker CLI를 이용한 진입점 테스트 6개, 실제 Docker의 NIC 없는 설정·기존 파라미터 복원 검증을 통과했다. 물리 Slave start/stop은 실행하지 않았으며 Motion Server·실제 장비는 조작하지 않았다. 커밋·푸시는 하지 않았다.

### 2026-10-26 중복 config 폴더 제거

- Docker가 사용하지 않는 config/*.env 예제를 제거하고 개발용 validate-fleet 기본 입력을 루트 .env로 통일했다. tests/fixtures와 과거 계측 기록은 유지했다.

### 2026-10-26 CiA402 프로파일·모델 어댑터 방향 정리

- 공통 CiA402 Drive 프로파일과 F-KR Internal 어댑터를 첫 구현 범위로 확정했다.
- FMI 실행 표준과 모델 의미 매핑을 구분하고 향후 공통 FMU 어댑터·모델별 매핑 방향을 기록했다.
- ADR-007에 Copley 제약, identity 호환성 및 전체 폴더 구조 제안을 작성하고 RF-016을 등록했다. 코드/설정/폴더의 실제 이관과 물리 시험은 수행하지 않았다.

### 2026-10-26 가상 디바이스·기능 모델 폴더 구조 확정

- 가상 디바이스 = EtherCAT Slave + 기능 모델, 기능 모델 = CiA402 Drive + 모델별 어댑터 + 동작 모델로 합의했다.
- src/ethercat_slave와 src/functional_model, 루트 device_descriptions·protocols/ipc를 확정하고 ADR-007·ADR-003·RF-016·전체 계획을 갱신했다.
- 기존 simulator/model_coupler 목표 구조 제안을 대체한다. 두 프로세스 실행 및 기존 CMMT identity 호환성은 유지한다. 이번 작업은 문서만 변경했으며 실제 폴더 이동·코드 구현·서버 재시작은 수행하지 않았다.

### 2026-10-26 RF-016 최초 구조 구현

- src/ethercat_slave 및 src/functional_model로 이관하고 CiA402 프로파일·F-KR Internal 어댑터·동작 모델을 분리했다. CMMT identity·ESI·확장 정보는 device_descriptions에 둔다.
- 외부 Motion Server 모델 스냅샷 런타임 의존과 --model-root를 제거했다. 운영 .env와 저장 파라미터는 유지했다.
- Windows/Linux Python 회귀, 800-cycle 이전 출력 비교, CTest 2개, 4축 IPC, Docker 저장값 검증·분리 network 시작/정상 종료를 통과했다. 실제 EtherCAT 혼합 라인·WKC·이동 시험은 미수행이며 RF-016을 완료로 표시하지 않는다.

### 2026-10-26 CiA402 기능 모델을 장치별 패키지로 재배치

- functional_model/cia402_drive 아래 profile·adapter·behaviour_model로 통합하고 공통 실행 기반은 상위에 유지했다. import·패키지 설정·테스트·문서를 갱신했다.
- 실행 중인 Linux 컨테이너는 재시작하지 않았다. 새 이미지는 다음 컨테이너 재생성 시 적용한다.
- 재배치 검증: Windows 53개 중 47개 통과(플랫폼 전용 6개 skip), Linux 51개 중 50개 통과(pysoem 모듈 1개 skip). 새 Docker 이미지의 임시 저장소 4축 초기화 통과. 기존 실행 컨테이너와 실제 state는 변경하지 않았다.

### 2026-10-26 BUS cia402-drive / 자체 모델 f_kr_cmmt

- .env·구성 검증·registry·모델 패키지·어댑터·테스트를 새 이름으로 변경했다. EtherCAT identity와 PDO는 기존 CMMT 호환 값을 유지한다.
- 사용자 정지 확인 후 Linux state JSON 4개와 .env를 백업·이관했다. 파라미터 값과 모드, 파일 권한·소유자는 유지했다. 백업: build/rename-cia402-cmmt-20261026T092304.

## 2026-10-26 — Copley FMU 1차 오프라인 구현

- [RF-017](RF/RF-017-copley-fmu.md): FMI3 CS runner, Copley PP 어댑터, Linux 소스 FMU 빌드 도구 구현.
- Stop/Halt 제외, 가상축 referenced bit15 항상 설정 합의 반영. Homing mode와 bit12를 강제 완료하지 않음.
- 실제 Linux FMU에서 선형/회전 PP 절대·상대 이동, Enable/Disable, Fault/Reset, 파라미터 효과 및 인스턴스 독립성 통과. 기존 F-KR baseline 회귀 통과.
- Linux 운영 컨테이너가 실행 중이어서 build/copley-offline에서만 시험. .env/저장 파라미터/운영 컨테이너 유지. 물리 시험·registry·저장소 연결·장애 격리는 후속.

## 2026-10-26 — Copley 설정·Docker·저장소 통합

- `copley_drive_sim` 모델 등록, `DEVICE_SIMULATOR_FMU_DIR` 및 읽기 전용 FMU 마운트 구현. 별도 파라미터 셋으로 8개 지원 파라미터 저장·복원. 모델 변경 시 기존 저장값 보호.
- Docker FMU 추출 영역 실행 권한 문제를 `/run/fmu` 전용 exec tmpfs로 해결. 오프라인 wheel 설치 지원.
- Windows 58개 통과/11개 skip, Linux 66개 통과/1개 skip. 실제 FMU Docker 5개 시험 및 혼합 2축 C++/Python IPC 검증 통과.
- 운영 컨테이너 유지, Linux build/copley-offline 및 별도 validation 이미지에서 검증. 물리 연동과 IPC 장애 격리는 미완료.

## 2026-10-27 — 초기화 OD 및 미지원 SDO 복구

- 원인: Copley 0x2000:01=0 거부 예외가 Python 모델 서비스 및 Slave 종료로 전파됨.
- 명령 해제 어댑터 처리 추가. SDO 실패는 IPC error → 프로젝트 C++ mailbox wrapper → 정상 Abort로 전달. KickCAT/마스터 원본 유지.
- 실제 FMU와 mailbox의 Abort 형식·실패 후 OD 보존·정상 SDO·PDO Operation Enabled 연속 시험 통과. 물리 NIC 미사용.
- Windows 72개 중 61개 통과/11개 skip. CTest 기존 2개 통과. Docker 재빌드 후 수동 재시험 준비. native crash/hang 격리와 물리 PySOEM 재검증은 후속.

### 2026-10-27 — 메일박스 응답 길이 후속 수정

물리 재시험의 초기화 OD Communication failed 원인은 FMU 변수 누락이 아니라 래퍼가 응답 backing buffer를 16바이트로 축소한 것이었다. EmulatedESC는 SM 마지막 바이트가 기록되어야 mailbox-full을 설정한다. 원래 메일박스 버퍼 크기는 보존하고 헤더 payload length만 10으로 설정하도록 수정했다.

실제 Copley FMU + IPC에서 0x2194:1~4, 0x607D:1~2, 0x6081/6083/6084, 0x60A4:1, 0x607F, 0x2183:12, 0x60C5/C6 조회를 검증했다. 추가로 모든 응답을 실제 EmulatedESC의 128바이트 mailbox SM에 기록하여 mailbox-full 표시를 확인했다. 기존 Abort 및 후속 PDO 시험도 통과했다. Linux binary/Docker 이미지 갱신, 실행 중 컨테이너는 자동 재시작하지 않았다.

### 2026-10-27 — Copley Halt 무시

Halt bit8 거부 예외 제거, FMU 전달 시에만 bit8 마스킹. OD 원본 및 다른 Controlword 비트 보존. 실제 FMU와 IPC 연속 처리 시험 통과, Docker 이미지 갱신. 운영 컨테이너 자동 시작/재시작 없음.

### 2026-10-27 — 진행 정리 및 모델 한계 확인

- RF-017에 현재 구현·배포 상태와 남은 검증을 통합 정리. 이전 검증 폴더 한정 기록과 현재 Linux 운영 소스/이미지 반영 상태를 구분.
- Copley FMU는 외부 하중 입력, 관성/마찰/중력 모델, 하중에 필요한 모터 토크 계산을 제공하지 않음. PT는 단순 목표 토크 1차 지연 추종이고 현재 어댑터는 PP만 사용. 사용자 요청은 한계 확인이며 추가 구현은 하지 않음.
- 지금까지의 구조 개편, Copley 실행기/어댑터, Docker/.env/저장소 통합, SDO Abort 및 mailbox/Halt 수정과 시험을 함께 커밋·푸시한다. 로컬 .env·state·FMU 바이너리·wheel·빌드 산출물은 제외.

- 커밋 전 최종 Windows 회귀: 74개 중 62개 통과, Linux 전용/실제 Linux FMU 12개 skip. staged diff 공백 검사 통과. 실제 Linux FMU 및 Docker, C++ mailbox/IPC 시험 결과는 위 각 수정 기록을 참조.

## 2026-10-28 — Diagnostic/Fault 설계 합의 반영

- ADR-008에 Motion Server와 동일한 데이터 계약·수명 주기, 오류별 검출 책임/영향 범위/상태 반영/Resolve 조건을 기록. RF-018에 후속 작업 등록.
- 미지원 요청과 지속 Fault, 모델 자체 Fault와 내부 실행 장애, 축 단위와 Host 단위 장애를 구분.
- 구현 전 남은 결정: 관리 인터페이스와 Fault Reset 범위, 피드백·재Enable, 검출 수치 및 잘못된 PDO, 이벤트 소유권/전달, 이력 보관. 32ms 제한이나 자동 복구는 미확정.
- 문서만 수정. 실행 코드·컨테이너·사용자 설정·저장 파라미터 변경 없음.

### 2026-10-28 — Fault Reset 및 Recovery 역할 보완

- ADR-008/RF-018에 어댑터·모델 드라이브 Fault를 처리하는 축 Fault Reset, Model Recovery, Master의 EtherCAT AL 오류 확인·상태 복구, Slave Recovery 및 전체 Restart의 역할을 기록했다.
- 축 Reset으로 공유 Slave를 재시작하지 않으며, 복구 성공 후 자동 Enable·이전 이동 명령 재실행을 금지한다. SDO Abort는 Reset 대상에서 제외한다.
- 다음 논의는 장애·복구 중 피드백 유효성 및 위치 재동기화·재Enable 조건이다. 관리 인터페이스, Reset의 acknowledge 연계와 어댑터 Fault 세부 코드는 미확정이다.
- 문서만 변경했으며 실행 코드·컨테이너·설정·저장 파라미터는 변경하지 않았다.

### 2026-10-28 — 장애 피드백 정책 및 재동기화 검토

- ADR-008/RF-018에 마지막 정상값 보관·피드백 유효성 분리, Master에 Fault 표시, 모델 준비와 운전 가능 상태 분리, 위치 불일치 시 Enable 차단 정책을 합의 내용으로 반영했다.
- 복구된 모델 위치를 새 기준으로 수락하고 Master/DT 재조회 후 새 명령으로 재개하는 절차는 미확정 제안으로 기록했다. Copley의 0 초기화와 상태 복원 제약, 좌표 offset의 한계를 명시했다.
- 문서만 변경. 실행 코드·컨테이너·설정·저장 파라미터 변경 없음.

### 2026-10-28 — 복구 모델 위치 수락 방식 확정

- ADR-008/RF-018의 재동기화 방식을 제안에서 합의로 변경했다. 사용자가 복구된 모델의 위치를 새 기준으로 수락하며, Copley 재생성 시 위치 0을 기준으로 재개한다.
- 이전 위치로 자동 이동, 좌표 offset, 이전 모델 상태 주입은 1차 구현 범위에서 제외한다.
- 다음 결정은 수락 대상 세션과 Master/DT 재조회 확인, 필요한 Reset·재Enable 및 이전 PDO 명령 재실행 방지 조건이다. 구현·실행 환경은 변경하지 않았다.

### 2026-10-28 — 복구 위치 수락 거부·보류 정책 합의

- ADR-008/RF-018에 수락하지 않은 축의 재동기화 대기·Enable/이동 차단과 EtherCAT 통신·진단 조회 유지 정책을 기록했다.
- 나중에 수락, Model Recovery 재시도, 시험 종료를 선택할 수 있다. 수락 대기는 새로운 모델 오류가 아니며 모델 복구 성공과 별도 상태로 표시한다.
- 자동 수락·이전 위치 자동 이동은 하지 않는다. 관련 예정 검증을 추가했으며 문서 외 실행 환경은 변경하지 않았다.

### 2026-10-28 — 운전 재개 정책 및 Motion Server PP 순서 확인

- 위치 수락의 세션 제한, 원인 해소 후 Reset, 새 Enable·PP 요청 요구, 이전 명령 폐기 및 관련 진단만 acknowledge하는 정책을 ADR-008/RF-018에 반영했다.
- Motion Server HEAD 1c159b6의 로컬 소스에서 Reset bit7 low/high/low 후 0x0006→0x0007, Enable 0x000F, PP 0x000F→0x003F→0x000F 및 SW bit12 ACK 대기를 확인했다. 서버 코드는 변경하지 않았다.
- Reset 펄스에 이전 운동 비트가 남는 문제를 시뮬레이터 명령 차단으로 처리하고, 준비 이후 새 bit4 edge를 수락하는 조건을 정리했다. 상태 확인 없이 Reset 완료 응답만 신뢰하지 않는다.
- 서버의 전체 축 Fault 검사 때문에 다른 축 신규 위치 명령도 차단될 수 있으며, 외부 클라이언트에 남은 요청은 PDO만으로 발행 시점을 식별할 수 없음을 기록했다.
- 문서 공백 검사를 수행했다. 이번 확인은 코드 검토이며 복구 기능 구현·물리 시험·컨테이너 재시작은 수행하지 않았다. 비PP 모드 재개 계약 및 관리 인터페이스는 후속 결정이다.

### 2026-10-28 — 관리 인터페이스·실행 중 복구 보류

- 사용자 요청에 따라 관리 API/CLI, Model/Slave Recovery, 위치 수락·재동기화 기능을 후속으로 미뤘다. 기존 설계는 보관하고 현재 범위가 우선함을 ADR-008/RF-018에 명시했다.
- 현재 복구는 Motion Server를 통한 축 Fault Reset과 수동 Docker 재시작으로 한정한다. 일반 축 Reset에는 위치 수락 API를 요구하지 않으며 모델 재생성·공유 Slave 재시작을 수행하지 않는다.
- Docker 재시작 후 버스 재연결/초기화·새 위치 확인·명시적 Enable·새 명령은 수동 절차다. 장애 시 EtherCAT Slave 유지 목표는 별도로 유지한다.
- 문서만 변경했으며 코드 구현·컨테이너 재시작은 수행하지 않았다.

### 2026-10-28 — RF-018 현재 범위 Fault/Reset 구현

- 축별 Diagnostic/Fault 상태와 마지막 정상 PDO 보관을 구현했다. 어댑터 입력 오류는 원인 수정 후 Reset, 계산/출력 오류·Host timeout/단절은 수동 Docker 재시작 대상으로 분리했다. 저장 실패는 Alarm/Abort로 처리한다.
- Motion Server의 bit7 펄스→0x0006→0x0007→새 Enable 순서를 적용했다. Reset-low에서 해제를 재확인하고 이전 Enable/PP 비트 재실행을 차단한다. Copley의 FaultInject가 남아 있으면 Reset을 거부한다. 장애 후 재Enable은 현재 PP 모드 범위다.
- C++ IPC를 전용 worker와 비동기 future로 분리하고 SDO mailbox도 비차단 처리로 변경했다. 개별 RPC deadline 기본 100ms(환경변수 10..5000ms), queue 최대 64, 축별 pending 1개. 시간 초과·단절은 재연결 없이 latch하고 ESC 응답을 유지한다.
- Windows 회귀 80개 중 67개 통과/13개 플랫폼·FMU skip, Linux 실제 FMU 포함 78개 중 77개 통과/1개 skip. 최종 피드백 유효성 보완 후 관련 15개 재검증 통과. CTest 3개 및 실제 FMU/비동기 mailbox 검증 통과.
- 격리 Docker + veth + PySOEM으로 F-KR 2축/Copley 2축 OP, 축 Fault·Reset·재Enable·PP ACK 확인. Host SIGSTOP/SIGKILL 각각 80주기 WKC=12/12, 전체 축 Fault 유지, 0x6041 조회·다른 모델 SDO Abort, 늦은 응답/Reset으로 Host Fault가 풀리지 않음 검증. 최종 이미지에서도 재통과했다.
- Linux 바이너리 및 ethercat-device-simulator:dev 이미지 반영. 실제 NIC·사용자 파라미터 파일은 시험에 사용하지 않았고 운영 컨테이너를 자동 재시작하지 않았다. 최종 확인 시 운영 이름의 컨테이너는 존재하지 않았다. Motion Server/Axis Panel 실제 물리 라인 검증은 남아 있다.
- ADR-008/RF-018에 구현 범위·설정·제약·수동 적용 절차를 기록했다. 관리 API·Model Recovery·위치 수락은 구현하지 않았다. 커밋·푸시는 요청되지 않아 수행하지 않았다.


### 2026-10-28 — JOG Fault 복원 수동 시험 확인 및 변경사항 정리

- Motion Server 「프로젝트 설계 및 의사결정」 스레드의 개별 축 Fault 대응 구현을 참조했다. Fault 검출 시 지령 정리·운전 허가 제거 및 Jog/Homing 이전 모드 PDO 복원을 수행하며, 자동 Reset/Enable과 다축 연계 정지는 하지 않는다.
- 사용자가 Copley virtual-axis-2에서 JOG 미지원 Fault를 발생시킨 뒤 PP 복원과 Motion Server 축 Fault Reset으로 정상 복귀함을 확인했다. 시뮬레이터에 JOG Reset 예외 처리는 추가하지 않았다.
- ADR-008/RF-018에 수동 시험 결과와 확인 범위를 기록했다. Host timeout/단절·Docker 재시작의 물리 검증 및 수동 시험 WKC/시간/주기는 이번 성공 보고에 포함하지 않았다.
- 이번 저장 범위는 시뮬레이터 저장소의 RF-018 Fault/Reset·비차단 IPC 구현, 테스트 및 관련 문서다. 별도 Motion Server 저장소의 변경은 포함하지 않는다.


### 2026-10-28 — 물리 라인 모델 정지 시험 중간 결과

- 사용자 확인: 축 Fault Reset 후 별도 Enable 및 새 PP 명령으로 운전 재개하는 수동 시험도 완료.
- 실제 Motion Server TCP 상태 조회로 기준 WKC 18/18, 6 slaves/5 axes, 전 축 속도 0 및 trajectory/homing 비활성을 확인한 후 모델 프로세스에 SIGSTOP을 전달했다. EtherCAT Slave 프로세스는 정지하지 않았다.
- MODEL_RESPONSE_TIMEOUT 진단과 Slave 생존을 확인했다. SIGCONT 후 모델은 PDO gap 오류 및 닫힌 IPC 연결의 BrokenPipeError로 종료됐으나 Slave는 계속 실행됐다. 이 경로는 모델 자동 복구 성공을 의미하지 않는다.
- 장애 후 약 11.45초 동안 bus/status 100회 조회에서 WKC 18/18, 불일치 표본 0. 가상축 4개의 Fault bit 설정 및 Operation Enabled 해제, 실제 축 Fault bit 미설정을 확인했다.
- 한계: 관측용 TCP 연결이 장애 전환 중 끊겨 연속 관측이 누락됐다. 위 수치는 주기별 전체 프레임 통계가 아닌 상태 조회 표본이며 전환 순간 WKC 무손실을 입증하지 않는다. 정상 세션에서 SIGKILL하는 독립 종료 시험은 재시작·버스 초기화 후 진행 예정.
- 원본 상태 표본: 로컬 ignored build/diagnostics/rf018-physical/timeout.json 및 post-timeout.json. SIGCONT 후 BrokenPipe traceback은 별도 진단 정리 검토 항목이며 이번에는 실행 코드를 변경하지 않았다.


### 2026-10-28 — 물리 라인 모델 강제 종료 시험 완료

- 사용자가 Docker 재시작 및 Motion Server 버스 초기화를 완료한 새 세션에서 시험했다. 시작 전 WKC=18/18, 6 slaves/5 axes, 축 Fault 없음, 실제 속도 전 축 0, trajectory/homing 비활성을 확인했다.
- 모델 프로세스에만 SIGKILL을 전달했다. MODEL_HOST_DISCONNECTED가 검출되고 supervisor에서 모델 exit_code=-9를 확인했다. EtherCAT Slave는 동일 PID로 살아 있었으며 재시작하지 않았다.
- 종료 전 3초와 종료 요청 이후 25초를 포함한 약 28.01초 동안 TCP bus/status 638회 조회에서 WKC는 모두 18/18이었다. 관측 연결 오류는 0건이었다. 가상축 4개는 Fault bit 설정·Operation Enabled 해제, 실제 축은 Fault bit 미설정을 확인했다.
- 이번 결과는 실제 NIC/혼합 버스에서 모델 종료 후 EtherCAT 통신 유지의 성공 근거다. 약 40ms 간격 상태 조회 표본이므로 모든 EtherCAT 주기의 WKC 무손실이나 최악 지연을 증명하는 결과로 해석하지 않는다. 앞선 SIGSTOP 시험의 전환 순간 관측 누락은 별도 한계로 남는다.
- 관측 클라이언트가 SSH 작업 중에도 heartbeat에 응답하도록 수신 경로를 분리했다. 이번 시험에서 TCP 관측 단절은 재현되지 않았다.
- 원본 증거: ignored build/diagnostics/rf018-physical/kill-samples.json, kill-summary.json. Windows/Linux 시계 차이가 있어 양쪽 타임스탬프를 직접 빼서 검출 지연을 산출하지 않는다.
- 시험 후 모델은 종료 상태, Slave는 생존 및 가상축 Fault 유지 상태로 남겼다. 자동 Docker 재시작·Reset·Enable·이동 명령은 수행하지 않았다. 장애 중 SDO 및 축 Reset 거부의 물리 검증은 이번 시험에 포함하지 않는다.


### 2026-10-28 — Host 장애 중 물리 SDO 조회 확인

- 사용자가 재시작한 정상 세션에서 모델 SIGKILL 장애를 다시 주입했다. 실제 속도 0·동작 비활성을 먼저 확인했고, 약 28.03초 동안 상태 조회 638회 WKC 18/18 및 동일 Slave PID 생존을 재확인했다.
- Motion Server API로 Master axis=3(virtual-axis-2)의 0x6041:0 uint16 조회 성공: 33304 / 0x8218, Fault bit 설정.
- 동일 축 0x6081:0 uint32 조회는 DEVICE_REJECTED, device_code=134217728(0x08000000)으로 정상 SDO Abort 전달. 모델이 없어도 메일박스 응답 및 EtherCAT 통신이 유지됐다.
- 시험 클라이언트의 조작권 요청은 AUTHORITY_BUSY(owner=1)로 거부됐다. 따라서 축 Reset은 아직 송신하지 않았으며, 조작권 해제 후 별도 확인해야 한다. 이 거부를 장치 Fault Reset 거부로 해석하지 않는다.
- 원본 응답: ignored build/diagnostics/rf018-physical/sdo-reset.json. 실행 코드는 변경하지 않았다. 모델 종료·Slave 생존·가상축 Fault 상태를 유지한다.


### 2026-10-28 — Host 장애 중 축 Fault Reset 해제 불가 확인

- 사용자 조작권 해제 후 테스트 클라이언트가 조작권을 정상 획득하고 Master axis=3(virtual-axis-2)에 system/axis/fault_reset 1회를 요청했다. Enable·이동·Docker 재시작은 요청하지 않았다. 시험 후 조작권 반환 성공(owner=null)을 확인했다.
- Reset 전후 Statusword는 0x8218로 동일하며 Fault bit 유지·Operation Enabled 해제를 확인했다. 이후 상태 조회 20회에서도 동일 조건과 WKC 18/18을 확인했다. 모델 프로세스는 종료 상태이고 Slave 프로세스는 계속 생존했다.
- Motion Server API 응답은 result=success, message="Axis Fault Reset completed.", fault_count=1이었다. 이는 Reset 명령 처리 완료이며 장치 Fault 해제 성공이 아니다. 이번 시험의 합격 기준은 실제 Statusword Fault 유지다. API 수준 실패/거부 응답이 반환됐다고 기록하지 않는다.
- 같은 세션에서 0x6041 읽기 성공(0x8218), 0x6081 읽기 정상 Abort(0x08000000)도 재확인했다. 증거: ignored build/diagnostics/rf018-physical/sdo-reset.json 및 reset-followup.json.
- 결과: Host 장애가 축 Reset으로 해제되지 않는 물리 검증 완료. 수동 Docker 재시작·버스 초기화로 복구해야 하며, 현재 시험 종료 시점에는 Fault 상태로 유지했다.


### 2026-10-28 — 사용자 Docker 재시작 후 정상 연결 복구 확인

- 사용자가 Docker 재시작 및 Motion Server 재연결을 수행한 후 읽기 전용 조회로 확인했다. 컨테이너 healthy, 신규 모델/Slave 프로세스 실행 및 CMMT_READY slaves=4를 확인했다.
- Motion Server initialized=true, runtime_state=normal, initialization_failure=null, diagnostic 정상. 통신 주기 0.004초, 6 slaves/5 axes 구성.
- bus/status 30회 조회 모두 WKC=18/18, 축 Fault 표본 0. 전 축 PP, 실제 속도 0, trajectory/homing idle. 가상축 현재 위치는 모두 0으로 조회됐다.
- 관측 시 전 축 Statusword에 Operation Enabled가 설정돼 있었다. 이번 확인에서는 Enable/이동 명령을 보내지 않았으며, 관측값만으로 사용자 Enable 여부나 초기화 중 자동 Enable 여부를 판정하지 않는다. 따라서 재시작 후 자동 Enable 방지의 합격 근거로 사용하지 않는다.
- 정상 연결·모델 재기동·Fault 해제까지 복구 확인 완료. 이 재시작 세션의 새 PP 이동 시험은 수행하지 않았다. 증거: ignored build/diagnostics/rf018-physical/recovery.json.


### 2026-10-28 — 모델 SIGSTOP 전환 재검증 및 현재 범위 완료

- 사용자 수동 확인: 재시작 후 Enable 경로 및 초기화 위치 기준 새 PP 이동(완료 전 확인 항목 1·2) 검증 완료 보고를 받았다. 개별 조작 순서의 계측 로그는 별도 수집하지 않았다.
- 정상 버스·축 Fault 없음·전 축 실제 속도 0·trajectory/homing 비활성을 확인한 뒤 모델에만 SIGSTOP을 전달했다. TCP heartbeat 수신을 독립 처리하여 SSH 조작 중에도 관측 연결을 유지했다.
- 약 3초 기준 구간, 15초 정지/timeout 관측, SIGCONT 후 5초를 포함해 약 23.32초 동안 bus/status 1,908회 조회. WKC 불일치 0, 모든 표본 18/18, 관측 연결 오류 0. 전환 구간의 이전 TCP 단절 문제는 재현되지 않았다.
- Linux 동일 시계 기준 SIGSTOP 시각 1793158859.4433532, MODEL_RESPONSE_TIMEOUT 검출 1793158859.5433724: 약 100.02ms. 이는 이 시험의 로그 기반 관측값이며 최악 응답시간 보장은 아니다.
- Slave 동일 PID 생존, 가상축 4개 Fault 및 Operation Enabled 해제, 실제 축 Fault 미설정 확인. SIGCONT 후에도 자동 Fault 해제·운전 재개 없음. 모델은 닫힌 IPC 세션에서 종료됐고 Slave는 유지됐다.
- 상태 조회는 약 10ms 대기 간격의 표본 관측이다. 모든 4ms EtherCAT 프레임의 WKC 무손실을 입증하는 전수 캡처는 아니며, 이를 이번 완료 범위에 추가하지 않는다.
- 증거: ignored build/diagnostics/rf018-physical/stop-retest-summary.json 및 stop-retest-samples.json.
- 결론: 합의한 현재 범위의 RF-018 검증 완료. 축 Fault/Reset, 원인 미해소 시 Fault 유지, Host 장애 중 Slave/통신 유지, 장애 중 SDO 응답, 수동 재시작 복구와 운전 재개를 확인했다. 관리 API·Model/Slave Recovery·위치 수락·비PP 장애 후 재개·다축 연계는 후속 범위다. 재개 시 BrokenPipe traceback 정리는 알려진 후속 개선 사항이며 Slave 유지 합격을 무효화하지 않는다.
- 시험 종료 상태: 모델 종료, Slave 생존, 가상축 Fault 유지. 정상 운전 복귀에는 사용자 Docker 재시작 및 Motion Server 버스 초기화가 필요하다. 이번 검증에서는 Enable·이동·자동 재시작을 요청하지 않았다.


### 2026-10-28 — RF-016/017 대조 및 RF-010 Profile Velocity 저장 통일

- RF-016/017/012의 물리 연동·장애 격리 미착수 표기를 RF-018 증거로 갱신했다. 기존 성능·세부 이동·저장 완료 기준을 임의로 삭제하거나 RF 전체 완료로 확대하지 않았다.
- 격리 Docker 기존 구성/저장 25개 통과. 임시 bind 저장소를 두 컨테이너에서 사용하여 저장/미저장 경계 및 실행 상태 미복원 확인. 이 시험 중 F-KR에서 0x6081이 저장 목록에 없는 차이를 발견했다.
- 사용자 결정으로 두 모델 모두 0x6081 영구 저장. F-KR 21개 OD/스키마 2, Copley 8개 OD/스키마 1 유지. 자동 구형 입력 허용 대신 명시적 이관 도구·원본 백업·엄격한 검증을 추가했다.
- Windows 관련 28개, 새 Linux 이미지 실제 Copley 포함 29개 통과. 잘못된 입력·목록, 원본 보존, 저장 실패, 이관 재실행, SDO 저장 후 새 인스턴스 복원 테스트 포함.
- Linux 운영 모델 프로세스가 종료돼 저장소 잠금을 해제한 상태에서 사용자 지정값 raw 100으로 cmmt-0/1을 이관했다. 원본은 state/cmmt-0.json.schema1.bak 및 cmmt-1.json.schema1.bak. 읽기 전용 검증 컨테이너에서 모든 기존값 보존 및 새 스키마 로드 성공 확인. Copley 운영 파일은 수정하지 않았다.
- 새 ethercat-device-simulator:dev 이미지 빌드 완료. 실행 중 Slave/기존 컨테이너는 교체하지 않았다. 단순 restart는 이전 이미지를 사용하므로 시작 스크립트로 재생성해야 한다. Motion Server 정지 후 전환 및 물리 SDO 저장·초기화 후 readback 검증 대기.
- Motion Server 초기화에서 저장 Profile Velocity readback을 PDO에 반영하는 코드와 0x000F 자동 Enable 단계를 확인했다. 저장소의 실행 상태 미복원과 Master 초기화 동작은 별개이며 서버 코드는 변경하지 않았다.


### 2026-10-28 — Profile Velocity 저장 이미지 운영 전환

사용자 정지 완료 응답 후 scripts/docker/start.sh로 컨테이너를 새 이미지로 재생성했다. 컨테이너 healthy 및 모델/Slave 신규 프로세스 기동을 확인했다. 저장 파일 cmmt-0/1의 6081:00은 64000000(raw 100)이다. Motion Server는 TCP listener가 남아 있고 bus_disconnected 상태였으므로 새 버스 연결 완료를 확인한 것으로 기록하지 않는다. 사용자에게 재연결·초기화를 요청했으며 그 이후 물리 SDO readback 검증 대기다. 이동·Enable 명령은 보내지 않았다.


### 2026-10-28 — 새 이미지 Master 초기화 후 물리 SDO readback

사용자 버스 재연결 완료 후 Motion Server API를 통해 실제 SDO를 조회했다. Master axis=1/2(F-KR virtual-axis-0/1)의 0x6081:0 uint32 모두 100(0x00000064)을 반환했다. 새 이미지에서 저장 파일 복원 후 Master 초기화와 주기 PDO 통신을 거쳐도 속도값이 유지됨을 확인했다. 서버 initialized=true/runtime_state=normal, 4ms 주기, 6 slaves/5 axes, 상태 조회 21회 모두 WKC 18/18 및 Fault 없음. 이동·Enable·파라미터 쓰기는 요청하지 않았다.

증거: ignored build/diagnostics/rf010-physical/startup-readback.json. 이번 값의 출처는 명시적 파일 이관이다. 실제 EtherCAT SDO 변경·저장 명령 후 재시작 복원 시험까지 수행한 것으로 확대하지 않는다. 해당 write/save/recreate/readback 경로는 다음 검증이다.


### 2026-10-28 — 실제 SDO 변경·저장·컨테이너 재생성 복원 시험

- 사전 확인: 조작권 사용 가능, 전 축 실제 속도 0, trajectory/homing idle, WKC 18/18. 대상은 Master axis=1(F-KR virtual-axis-0/cmmt-0), axis=3(Copley virtual-axis-2/copley-2)로 한정했다. 변경 전 0x6081 값은 두 축 모두 raw 100이며 로컬 증거에 보관했다.
- system/axis/profile을 사용해 F-KR raw 111, Copley raw 123으로 설정했다. 해당 서버 경로는 0x6081 SDO 쓰기와 RxPDO 속도 갱신을 함께 수행하므로 순환 PDO에 의한 기존값 덮어쓰기를 방지한다. system/axis/param_read로 실제 SDO readback 후 system/axis/param_save를 요청하고 재조회했다. 모두 성공.
- scripts/docker/start.sh로 컨테이너를 새로 생성하고 system/bus/reconnect로 버스를 초기화했다. 이후 실제 SDO readback이 F-KR 111, Copley 123으로 유지됨을 확인했다. 따라서 파일 이관만이 아닌 물리 쓰기·저장·재생성·Master 초기화 경로 검증이다.
- 시험 완료 후 동일 API로 두 축의 속도를 raw 100으로 복원·저장하고 SDO readback 및 운영 JSON에서 64000000을 확인했다. 다른 가상축의 저장 속도도 100이다. 복원 후 추가 재생성은 하지 않았다. 시험 조작권 반환 완료. 이동 명령과 별도 Enable 요청은 보내지 않았다.
- 통신은 WKC 18/18이며 가상축 Fault 없음. 단, 재연결 후 실제 축 A0에 Fault가 발생/관측됐다: 0x6041=0x8638, 0x603F=0x8188. 실제 축에 Reset이나 파라미터 쓰기는 하지 않았다. 오류 원인은 이번 시험에서 확정하지 않았으며 전체 장비 정상 상태로 보고하지 않는다. 서버 reconnect 초기화가 실제 축에도 영향을 준다는 경계를 유지한다.
- 증거(ignored): build/diagnostics/rf010-physical/save-original.json, save-write.json, save-reconnect.json, save-verify.json, save-restore.json, post-reconnect-real-axis-diagnostic.json.
- 결과: 두 모델의 0x6081 물리 저장·재생성 복원 및 Master 초기화 후 유지 검증 통과. RF-010 전체의 관리 API·실제→가상 동기화·revision/백업 정책 등은 완료 처리하지 않는다.


### 2026-10-28 — RF-010 잔여 검증 완료 및 후속 분리

- 사용자 합의로 관리 API RF-019, 양방향 동기화 기존 RF-009, revision/변경 이력 RF-020으로 분리했다. RF-010 현재 범위 완료 기준을 재정리하고 각 항목 근거를 연결했다.
- Linux 격리 Docker에서 부분 기록/replace 전/replace 후 실제 writer SIGKILL, 잠금 회수·재저장, 백업 복원·명시적 초기화 시험 추가. 관련 회귀 30개 통과. 전원 차단 시험이 아님을 명시했다.
- 실제 Motion Server를 통해 가상축 4개의 전체 저장 항목 58개를 SDO로 읽고 파일과 바이트 단위 일치 확인(불일치 0), WKC 18/18. 운영 저장값·실제 축·컨테이너는 이번 검증에서 수정/재시작하지 않았다.
- 초기화 시 쓰기 대상과 저장 목록을 대조하고 0x6081 readback→PDO 경로, 프로파일/실행 상태 경계, 파일 부재와 손상의 차이, 백업 복원·초기화 절차를 RF-010/ADR-004에 기록했다.
- RF-010 현재 범위를 완료 처리했다. 실제 축 A0의 이전 Fault를 이번 결과로 정상 복귀했다고 간주하지 않는다. 커밋/푸시는 아직 수행하지 않았다.


### 2026-10-28 — RF 상태 표시 형식 통일

- 모든 RF 본문 제목 바로 아래에 현재 상태(예정/진행 중/보류/완료)와 상태 상세를 배치했다. 운영 변경 안내나 등록일보다 현재 상태가 먼저 보이도록 정리했다.
- 날짜별 계측 보고서는 검증 기록으로 구분하고 상위 RF의 현재 상태로 연결했다. RF README 최상단에 전체 현재 상태 표를 추가했다.
- 기존 완료 범위·검증 이력은 보존했으며, 진행 중 항목을 새로 완료 처리하지 않았다. 실행 코드·운영 환경은 변경하지 않았다.


### 2026-10-28 — RF-011 검증 보고서 분리

- Doc/RF에는 RF-011-device-configuration.md 본 문서만 남겼다. 검증 보고서 3개와 집계 JSON 1개를 Doc/Validation/RF-011로 이동했다.
- 루트 README, 프로젝트 계획, RF 목록/본 문서, 작업 일지 및 보고서 간 상대 링크를 새 위치에 맞췄다. 본 문서로 돌아가는 링크와 JSON 링크도 확인했다.
- 기존 검증 내용·수치·현재 RF 상태는 변경하지 않았다.


### 2026-10-28 — RF-011/012/016/017 기존 근거 재대조

- 사용자 확인: 실제 축·IO + F-KR 2축 + Copley 2축 혼합 환경에서 이미 계속 검증했다. 혼합 연결 시험을 신규 작업처럼 제안했던 부분을 정정했다.
- RF-011은 .env 구성 회귀, 4축 OD/PDO/모델 독립성, 순서 재배치/parameter_set 시험, 사용자 물리 동작 및 RF-010/018 근거를 종합해 현재 기능 범위 완료 처리했다. 물리 케이블 재배열·장시간 성능을 검증했다고 확대하지 않았다.
- RF-012/016/017은 확인된 부분을 완료로 반영했다. 배포/Slave 자체 실패/미시험 배치, 현 구조 계측, Copley 물리 세부 이동·파라미터 효과 등 기존 기준의 실제 미검증 항목은 남겼다. 신규 시험 시간·합격 수치는 추가하지 않았다.
- 과거 상세 기록은 각 Doc/Validation/RF-번호/history-through-20261028.md로 보존하고 본문은 현재 범위/판정/잔여 항목 중심으로 정리했다. RF 목록·루트 안내·프로젝트 계획도 맞췄다.
- Linux 문서만 변경했다. 실행 코드·운영 .env/state·컨테이너·Motion Server를 변경하거나 새 물리 시험을 수행하지 않았다.


### 2026-11-03 — RF-012 Slave 자체 종료 시험

- 사용자 준비 완료 후 정지·WKC 18/18을 확인하고 Slave에만 SIGKILL. supervisor 감지와 모델 SIGTERM 정리, 컨테이너 exit 1/unhealthy를 확인했다.
- Motion Server는 BUS_CONNECTION_LOST를 보고하며 API 응답 유지. state JSON 해시 불변.
- Simulator 재생성 healthy/ready 확인, 사용자 Master 재연결 후 최종 복구 확인 대기. 상세는 Doc/Validation/RF-012/slave-exit-20261103.md. 실행 코드 변경 없음.


### 2026-11-03 — RF-012 Slave 장애 후 재연결 복구 확인

- 사용자 Master 재연결 완료 후 읽기 전용 조회: 서버 normal/initialized, 4ms, 진단 정상. 약 3초간 30회 WKC 18/18, 불일치 0.
- 전 축 Fault bit 없음·속도 0, trajectory/homing idle. 가상축 위치 0, 컨테이너 healthy 및 모델/Slave ready 확인. Enable·이동 명령은 보내지 않았다.
- Slave 자체 종료 감지·모델 정리·컨테이너 오류 종료 및 수동 재기동/재연결 항목 완료. RF-012 전체의 배포 재현성·NIC/성능·배치 조건은 남긴다. 원본 recovery.json은 Linux build/diagnostics/rf012-slave-exit-20261103에 보관했다.


### 2026-11-03 — RF-017 Copley 물리 이동·파라미터 효과 확인

- 사용자 조작권 해제 후 가상 Axis 3만 시험. Enable 단독 미전이 및 manualCW advanced_only 거부를 기록하고 기존 Fault Reset→Enable로 진행했다.
- 절대 10mm, 상대 -4mm→6mm 및 속도/동일 가감속 효과 확인. 복귀 포함 9회 이동, 486개 상태 표본 WKC 불일치 0. 비대상 가상축 위치 변화 0, 실제 축 피드백 변동 약 0.001mm.
- 위치 0 및 속도/가감속 100/500/500 복원·SDO readback, Disable·조작권 반환 확인. 영구 저장·실제 축 명령·코드 변경 없음.
- 상세 Doc/Validation/RF-017/physical-motion-20261103.md. RF-017 잔여는 혼합 장시간 정량 성능이며 상대 이동 API와 FMU relative bit 검증을 구분했다.


### 2026-11-03 — RF-017 혼합 가상 4축 10분 반복 운전

- 첫 준비 시 F-KR 미원점으로 다축 PP handshake 실패, Copley는 부분 이동. 가상축 Disable·설정 복원 후 F-KR만 Home하고 모두 0으로 정렬하여 본 시험 수행. 실제 축 명령 없음.
- 4ms 설정, 가상축 0↔10mm/10mm/s, 600.912초·542편도/271왕복. 조회 표본 WKC 불일치·Fault 없음. 가상축 위치 0·원래 속도100·Disable·조작권 반환 및 SDO 복원 확인.
- 프레임 처리 평균0.020407/최대0.160152ms, IPC 실패0. 수신 간격 최대21.998ms·8ms 초과10회이므로 4ms 전수 준수로 보고하지 않는다.
- RF-017 초기 연동 범위를 이번 관측 조건으로 완료 처리. RF-016 동일 조건 2축 비교 및 지터 원인 분리, RF-012 Docker/native 비교는 남긴다. 상세 Doc/Validation/RF-017/mixed-endurance-20261103.md.


### 2026-11-03 — Windows 송신/Linux 커널 수신 동시 캡처

- 정지 공통65초와 이동 준비/복원 포함140초 구간의 LRW 프레임을 대응 비교했다. 호스트 시계 차이를 편도 지연으로 해석하지 않았다.
- 이동 중 Windows 11.311ms/Linux 11.320ms의 같은 프레임 간격 확인. 이번 긴 간격은 Windows 송신 단계부터 존재, 앱/OS/드라이버 내부 원인 및 과거22ms 사건은 미확정.
- 4축121.844초·55왕복 정상, 설정·위치 복원·Disable·조작권 반환. 코드/운영 설정 변경 없음. RF-016 및 Validation 보고서 갱신, 동일 조건2축 비교는 남음.

## 2026-11-03 RF-012 격리 빌드 재현성 검증

- [별도 checkout 검증](Validation/RF-012/build-repro-20261103.md): 새 venv/Conan 캐시에서 KickCAT·Simulator·Copley FMU 재빌드 및 새 Docker 이미지 생성. CTest 3개, Python 39개(1 skip), 실제 FMU 7개 및 혼합 4축/SDO gateway 통과.
- 운영 컨테이너 ID/시작 시간 유지. NIC와 운영 state에 접근하지 않았다. 오프라인 입력 재사용 및 새 PC 배포 한계 명시.
- 사용자 결정: Motion Server가 비RT 환경이므로 추가 지터 원인 조사는 진행하지 않는다. 기존 측정 결과를 RT 성능 보장으로 해석하지 않는다.

## 2026-11-03 RF-012 오프라인 배포 도구

- Python runtime/Conan bootstrap wheel 버전·해시 및 Docker base digest 고정. Conan cache archive도 해시로 식별.
- offline.py export/verify/load-image/restore/rebuild와 새 PC 매뉴얼 추가. 운영 .env/state 제외 및 자동 시작 없음.
- 묶음만 사용한 전체 재빌드 통과. CTest 3개, unit 47개(1 skip), 실제 FMU 7개 및 혼합 4축/SDO gateway 통과. 운영 컨테이너 ID/시작 시간 유지.
- [상세 결과](Validation/RF-012/offline-deployment-20261103.md). 새 PC/OS 확인과 NIC·배치 검증은 남음.

## 2026-11-03 Docker Builder 통합

- Docker 다단계 빌드로 C++ 의존성/KickCAT/Simulator/Copley FMU를 컨테이너에서 빌드. Docker 경로의 호스트 compiler/Conan cache 의존 제거.
- 내장 FMU 기본값 및 기존 외부 FMU 경로 선택적 override. schema 2 bundle은 Builder 이미지와 소스 의존성 포함.
- CTest 3개, unit 48개(1 skip), 실제 FMU 7개, offline rebuild 및 최종 runtime 내장 FMU 혼합 4축/SDO 검증 통과. 운영 컨테이너/.env/state 유지.
- [검증 결과](Validation/RF-012/multistage-build-20261103.md), [매뉴얼](../scripts/deployment/README.md). 물리 적용은 아직 하지 않음.

## 2026-11-03 새 Docker 이미지 사용자 수동 검증 완료

- 사용자 확인: 새 이미지로 수동 테스트 완료, 정상 동작 확인. RF-012와 다단계 빌드 검증 기록에 반영. 별도 상세 계측 수치/개별 항목 로그는 추가하지 않음.
- state JSON 백업의 Permission denied를 반영하여 sudo cp -a / sudo diff -qr 절차 및 원복 범위를 매뉴얼에 명시.
- 새 이미지 수동 적용 확인은 완료. RF-012 전체는 별도 잔여 기준 때문에 진행 중 유지.

## 2026-11-03 후속 작업 범위 조정

- 사용자 결정: NIC 검증 보류. 필요 시 별도 RF로 분리하며 현재 RF 신규 발행/시험은 하지 않음.
- Omniverse DT 연동은 추후 진행하며 현재 다음 작업으로 추진하지 않음. RF-012의 후속 범위 표기 갱신.
- 새 PC/OS·동일 Edge 배치·Docker/native 비교의 상태는 별도로 유지하며, 이번 결정만으로 RF-012 전체를 완료 처리하지 않음.

## 2026-11-03 RF-014 구조 합의

- EtherCAT Slave 내부 OD 접근 / PDO 매핑 관리·검증 / PDO 변환 모듈 구조를 RF-014에 반영. 통신용 OD는 Slave가 소유하고 장치 OD·동작·모델 Fault는 기존 기능 모델/프로파일/어댑터에 연결. 장치 파라미터 중복 소유 금지.
- Master PDO 배치와 모델 데이터 계약 분리. 필수/선택 OD, 누락 항목 처리, 후보 설정/적용/복원, 형식·상한, 초기화/모델 계약 순으로 결정할 사항 정리. Controlword/Statusword 필수 등은 아직 제안으로 표시. 구현·시험 미착수.

## 2026-11-03 RF-014 SDO 및 PP 목표값 정책 합의

- Mode/Target Position/Profile Velocity의 PDO 제외·SDO 설정 허용. 기능 모델 OD 반영 완료 후 성공 응답, 다음 모델 계산 주기 적용, 축별 쓰기/계산 순서 보장.
- PDO/SDO는 같은 OD를 사용하고 선택 Rx 누락 시 값을 유지. PP 목표 SDO 변경만으로 이동 시작/현재 목표 변경하지 않으며 새 시작 요청에서 실행 목표 확정. 재매핑 후 이전 이동 자동 재개 금지.
- Profile Velocity의 이동 중 효과는 모델의 기존 동작 의미 유지. F-KR/Copley 어댑터에서 공통 PP 정책 보장. 다음 논의는 재매핑 적용·실패 복원 절차. 구현·시험 미착수.

## 2026-11-03 RF-014 재매핑 적용·실패 복원 합의

- PRE-OP에서 후보 작성/SDO 조회, 개별 잘못된 쓰기는 Abort로 거부. SAFE-OP 요청 시 전체 검증 후 Slave별 Rx·Tx 배치를 함께 적용.
- 전체 검증 실패는 PRE-OP 및 프로세스 유지. Master가 후보를 수정하거나 이전 매핑을 명시적으로 재설정하며 자동 rollback 운전은 하지 않음.
- 재매핑 후 PP 시작은 시작 비트 0 확인 후 새 0→1 edge 필요. 다음 결정은 지원 OD/필수 항목·매핑 형식/상한. RF-014에 반영, 구현·시험 미착수.

## 2026-11-03 RF-014 미지원 범위 확정

- 사용자 결정: 동일 OD 중복 매핑 및 PDO mapping/assignment Complete Access 쓰기는 미지원. 1차 제한이나 후속 지원 예정 항목으로 두지 않음.
- 개별 Subindex SDO 쓰기 방식 유지. Complete Access 읽기 등 기존 기능 제거로 확대하지 않음. RF-014 미지원 범위 및 거부 회귀 기준 반영.

## 2026-11-03 RF-014 Complete Access 읽기 미지원 확정

- 사용자 추가 결정: Complete Access 읽기도 미지원. 이전 읽기 유지 제안 철회. CoE SDO 읽기·쓰기 모두 개별 Subindex 방식으로 처리하며 Complete Access 요청은 정상 Abort로 거부. 후속 지원 예정 아님.
- RF-014에 미지원 광고/응답 일치 및 SOEM/PySOEM의 개별 접근 기반 탐색·매핑 호환성 확인 항목 반영. 구현·시험은 아직 수행하지 않음.

## 2026-11-03 RF-014 1차 PDO 구성 범위 합의

- Slave당 Rx/Tx 각 1개, 현재 기본 PDO 항목부터 지원, Controlword/Statusword 필수. 나머지는 제외 가능하며 Rx OD 값 유지/Tx 송신 생략. 바이트 정렬 및 8비트 배수 padding(Rx 무시/Tx 0) 합의.
- 최대 항목 수/바이트 수는 코드 확인 후 결정. 다음 논의는 재시작 매핑 정책 및 IPC 계약. 구현·시험 미착수.

## 2026-11-03 RF-014 범위 변경: .env 고정 매핑

- 사용자 결정: 시작/재시작 시 .env 매핑 사용, 실행 중 SDO 매핑 변경 금지. 기존 후보/SAFE-OP commit/SDO 복원 논의는 대체됨. 매핑 세대 번호는 현재 필수 요구에서 제외.
- OD 소유권 및 FMI/IPC 경계는 코드 확인 후 설명·논의 중. Master의 기존 PDO 초기화 쓰기와 호환성 확인 필요; 예외를 임의로 도입하지 않음.

## 2026-11-03 RF-014 마지막 적용 PDO 매핑 영구 저장·복원 합의

- 사용자 최종 결정: 마지막 적용 성공 PDO 매핑 유지·영구 저장·Simulator 재시작 후 복원. .env 초기 매핑 설정 없음.
- PRE-OP 개별 SDO 재설정, SAFE-OP 전환 시 검증·적용 및 실패 시 PRE-OP 유지 정책 유효. 앞선 .env 고정 매핑/SDO 변경 금지 제안 철회.
- 후보 작성/실패가 마지막 적용 매핑을 대체하지 않음. 최초 실행·저장 실패/손상·적용/저장 완료 순서·OD/IPC 상세는 미결정으로 분리. RF-014 본문 충돌 정리, 구현·시험 미착수.

## 2026-11-03 RF-014 파라미터·PDO 매핑 저장 파일 통합

- 사용자 동의: 기존 parameter_set 장치 파일 하나에 영구 파라미터와 마지막 적용 PDO 매핑을 별도 영역으로 저장. 별도 매핑 원본/사본은 두지 않음.
- 영역별 저장 시점 분리, 타 영역 미저장 변경 저장 금지. 단일 저장 모듈의 직렬 처리 및 원자 교체로 최신 저장값 보존. 스키마/이관 및 상세 실패 정책은 후속 결정.
- 다음 논의: Functional Model 프로세스의 축별 공통 OD 소유권과 어댑터 연결. 구현·시험 미착수.

## 2026-11-03 RF-014 최초 실행·저장/복원 실패 처리 전체 제안 보완

- 기존에는 미결정 항목 요약만 기록돼 있어, 최초 실행(매핑 없음/PRE-OP), 검증·준비·원자 저장·활성화 순서, 저장 실패, 처리 중 종료, 복원 실패 및 진단/재설정 경로의 전체 제안을 추가 기록.
- 저장 위치는 최근 합의대로 기존 parameter_set 장치 파일 하나. 별도 매핑 파일 제안 폐기. 타 영역의 최신 저장값 보존 및 미저장 파라미터 저장 금지 유지.
- 파일 전체 손상과 매핑 영역 오류를 구분하고, 저장 확정/런타임 활성화 경계 등 미확정 사항을 명시. 전체 처리 제안을 합의·구현 완료로 표시하지 않음.

## 2026-11-03 RF-014 전체 구조 및 용어 합의

- 하나의 논리 OD/접근 창구, 객체별 소유(통신 객체=Slave, 장치 값=CiA402 Drive 공통 저장소), 모델별 어댑터 및 동작 모델, 기능 모델 프로세스의 저장 모듈 구조를 RF-014에 반영. F-KR/Copley OD 소유권 공통화는 합의됐으나 구현 미착수.
- “기능 모델”은 상위 구성, “동작 모델”은 F-KR/FMU 계산 구성으로 구분. 어댑터가 OD 입력을 동작 모델에 전달하고 계산한다고 표현. 새 “축 실행부” 설계 모듈을 추가하지 않음.
- 주기 Rx/OD/동작 모델/Tx 흐름 및 매핑 저장·복원 전달 경계 기록. 다음 결정은 IPC 메시지/전환 동기화 계약, 이어 저장 상세 정책·스키마/이관.

## 2026-11-03 RF-014 IPC 계약 합의

- 시작 시 OD 메타데이터/저장 매핑 교환, 주기 요청·응답에 장치/요청/매핑 세대 및 Rx/Tx 값·진단 포함. SDO 실제 반영 후 성공 응답.
- 매핑 정보는 시작/변경 시 공유. 전환 전 이전 요청 정리·새 구성 준비 확인, 이전 세대 지연 응답 배제. 동작 모델의 OD 읽기/계산은 기능 모델 프로세스 안에서 수행.
- RF-014 반영. 다음 논의는 저장/활성화 완료 순서 및 실패·복원 처리. 구현 미착수.

## 2026-11-03 RF-014 저장 확정·활성화·복원 정책 합의

- 검증→이전 요청 정리→양쪽 준비→장치 파일 저장 확정→양쪽 활성화 확인→SAFE-OP 허용. 저장 확정이 복구 기준이며 “마지막 적용 성공” 대신 “마지막 저장 확정” 매핑으로 표현.
- 저장 전 실패는 이전 저장본/PRE-OP 유지, 저장 후 활성화 실패는 새 저장본 유지·운전 차단. 재연결 Master는 매핑 조회.
- 최초 매핑 없음은 PRE-OP 설정 대기. 유효 파라미터+부적합 매핑은 진단/재설정 허용, 파일 전체 손상/파라미터 복원 불가는 자동 초기화 없이 수동 복구. 다음은 파일 스키마·이관.

## 2026-11-03 RF-014 파일 비호환 처리 확정

- 사용자 결정: 비호환 저장 파일은 오류. 자동 이관/초기화/덮어쓰기 및 별도 이관 명령 없음. 이전 이관 기능 제안 철회.
- 이번 개발 전환만 현재 설정 보존 없이 새 형식 초기화 허용. 새 스키마 구현 시 수행하며 이번 문서 변경에서는 실제 파일을 수정하지 않음. 제품 일반 정책과 분리.

## 2026-11-03 RF-014 PDO 상한 조사

- KickCAT input/output 4096바이트, 현재 SM Outputs/Inputs 주소 간격 1024바이트, IPC 1MiB 확인. 현재 rx_size/tx_size 및 FMMU 판정은 동적 매핑 연계 수정 필요.
- 제품 지원 상한 Rx/Tx 각각 64바이트·16항목(padding 포함)을 제안 상태로 RF-014에 기록. 초과 판정 가능한 SDO 단계 거부 및 SAFE-OP 전 전체 재검증 정책 합의 반영. 구현·성능 검증 아님.

## 2026-11-03 RF-014 PDO 상한 확정

- 사용자 동의: Slave별 RxPDO/TxPDO 각각 최대 64바이트·16항목. Padding 포함, count subindex 0 제외.
- 확인 가능한 SDO 쓰기 단계에서 초과 요청 거부하고 SAFE-OP 전 전체 재검증. 다음 논의는 오류별 SDO/AL 상태/진단/축 Fault 반영 기준. 구현·시험 미착수.

## 2026-11-03 RF-014 오류별 처리 정책 합의

- 설정 요청 오류는 SDO Abort, 전체 불완전 구성/저장 실패는 SAFE-OP 거부·운전 차단. 저장 확정 후 활성화 실패는 새 저장본 유지 및 수동 재시작. 복원 매핑 부적합은 PRE-OP 재설정, 파일 비호환/전체 손상/파라미터 복원 불가는 수동 복구.
- 설정 오류만으로 축 Fault를 만들지 않음. IPC/동작 모델 장애는 RF-018 유지. 축 Fault Reset은 매핑/저장 오류를 해제하지 않음.
- RF-014 처리표 및 검증 기준 반영. 다음 논의는 저장 파일 필드/무결성 검사. 구현·시험 미착수.

## 2026-11-03 RF-014 장치 파일 형식 합의

- 공통 schema_version/identity, parameters.values/checksum, pdo_mapping(null 또는 revision/rx/tx/checksum) 합의. 매핑 항목은 index/subindex/bit_length·배열 순서로 표현하며 크기/오프셋은 계산.
- 영역 checksum에 스키마/identity 포함. 파일 없음은 신규 기본 파라미터+매핑 null 생성, 비호환/파라미터 손상은 오류, 유효 파라미터+매핑 부적합은 진단/재설정 대기. 이관 기능 없음.
- 다음 논의는 IPC 메시지 표현과 요청/응답 연결, 이후 구체적인 오류 코드 대조. 구현·시험 미착수.


## 2026-11-03 RF-014 저장 분리 및 IPC 책임 경계 정정

- 이전 통합 파일 형식/단일 저장 모듈 기록을 대체한다. Slave는 별도 매핑 파일, 기능 모델은 기존 parameter_set 파라미터 파일을 각각 저장·복원한다.
- IPC에서 매핑 내용·세대·준비/저장/활성화 요청을 제외한다. OD 정의·값 접근 및 동작 모델 계산 요청/결과만 교환한다.
- RF-014 구조도·저장 순서·파일 형식·IPC·완료 기준을 수정했다. 매핑 파일 경로/키와 구체적인 IPC 표현은 상세 설계로 남긴다.
- 문서만 변경. 실제 저장 파일·코드·실행 환경 변경 및 구현/시험 없음.


## 2026-11-03 RF-014 구현 착수 및 오프라인 검증

- 문서 전체 검토의 충돌 6건을 정리하고 구현 진행. Slave 매핑 관리자/영구 저장/SAFE-OP 래퍼, 공통 OD 주입 및 OD IPC를 추가했다.
- 기존 파라미터·.env·KickCAT 서브모듈은 변경하지 않았다. 실제 NIC/버스 운전 시험은 사용자 복귀 후 수행한다.
- 오프라인 시험 중 Copley FMU가 Disable Voltage 이후 이전 이동을 유지하는 것을 발견해 어댑터에서 새 PP 시작 전 이동을 차단하고 실제 FMU 회귀 시험을 추가했다.
- 시험 전용 Docker 태그 ethercat-device-simulator:rf014로 빌드한다. 기존 dev 이미지와 운영 컨테이너는 전환하지 않는다. 세부 검증 범위는 RF-014의 구현 검증 절 참조.

- 최종 검증: C++ 5/5, Python 55 통과·1 skip, Linux Copley FMU 8/8, 혼합 2축/4축 및 격리 runtime 시작 통과. 검증 보고서: [RF-014](Validation/RF-014/2026-11-03-offline-implementation.md). 이미지 :rf014 빌드 완료; 물리 시험 및 운영 이미지 전환은 미실시.


## 2026-11-04 RF-014 변경 매핑 물리 시험

- 사용자 1~3번 수동 확인 완료 및 Motion Server 연결 해제 후 Windows PySOEM으로 시험.
- 가상 4축 Rx3/Tx12 변경 구성, SDO PP 이동, 정상 Abort 20건, WKC 427/427 정상. 재생성 복원 후 125/125 정상.
- F-KR은 Homing 참조 설정 후 의도 목표와 실제 위치를 비교했다. 기본 매핑으로 복원하고 전 Slave PRE-OP/AL error 0 확인.
- [상세 보고서](Validation/RF-014/2026-11-04-physical/README.md). 제품 코드 변경 없음.

- RF-014 완료 기준에 기존 검증을 반영하고 잔여 검증을 전체 적용 실패·저장 경계·IPC 전환 장애·PP 재개·축별 매핑 독립성으로 정리했다. 별도의 RT 보장/장시간 시험 조건은 추가하지 않았다.


## 2026-11-04 RF-014 전체 적용 실패·재시도 검증

- Slave self-test에 필수 Controlword/Statusword 누락과 Rx/Tx assignment 미완료 4조건을 추가했다.
- 실제 AL 상태 전환에서 PRE-OP+오류 유지, 후보 readback·활성/저장본 보존, AL 오류 확인 후 수정/SAFE-OP 재진입·진단 해제를 확인했다.
- F-KR 4축 및 F-KR/Copley 혼합 4축, 재시작 전후 총 64/64 통과. CTest 5/5 통과.
- [검증 보고서](Validation/RF-014/2026-11-04-mapping-rejection/README.md). 제품 처리 변경·운영 이미지 전환·물리 버스 조작 없음.
- RF-014는 진행 중. 저장 실패 경계, IPC 장애 전환, PP 재개, 축별 매핑 독립성 검증이 남는다.


## 2026-11-04 RF-014 저장 실패·복원 경계 검증

- 시험 전용 linker wrap으로 write/fsync/rename 실패, 저장 확정 전후 자식 프로세스 종료, 활성화 경계 모의 실패를 검사했다. 저장 경계 7/7, 복원 분류 3/3, CTest 6/6 통과.
- 혼합 4축 실제 ESM 저장 실패 차단/복구 8/8, 실제 초기화 스키마·체크섬·부적합 매핑 3/3 통과.
- Docker 빌드 시험 목록에 새 대상을 포함했다. 제품 처리 코드 및 운영 이미지/버스/저장 파일은 변경하지 않았다.
- [보고서](Validation/RF-014/2026-11-04-storage-boundaries/README.md). 다음 잔여 항목은 IPC 장애 전환, PP 재개 조건, 축별 매핑 독립성이다.


## 2026-11-05 RF-014 재매핑 전환 IPC 장애 검증

- 물리 프레임 루프의 SAFE-OP 대기 조건을 공통 함수로 추출하고 같은 응답 pump를 사용하는 NIC-free 시험을 추가했다.
- 정상 지연, 활성/비활성 응답 타임아웃, 실제 임시 Host 정지/종료, 이전 세션/요청 응답 거부를 F-KR 및 Copley 혼합 구성에서 16/16 확인했다.
- 비활성 완료 전 매핑 적용/저장 차단, Host Fault 유지, 4 ESC BRD WKC=4 지속 확인. CTest 6/6 및 기존 매핑/저장 통합 회귀 통과.
- [보고서](Validation/RF-014/2026-11-05-remap-ipc/README.md). Docker 빌드 검증 목록에 추가. 운영 이미지/물리 버스/운영 저장소 변경 없음.
- RF-014 잔여 항목: PP 재개 조건, 축별 매핑 독립성.


## 2026-11-05 RF-014 PP 재개·축별 독립성 및 이미지 빌드

- 혼합 4축에서 진행 중 SDO 목표 변경, OP/PRE-OP/SAFE-OP 재매핑, 유지된 시작 비트 차단 및 새 시작 요청 이동, 다른 축 OD·상태·매핑·저장본 불변을 확인했다. 재시작 전후 8/8 통과.
- F-KR 비활성화 후 내부 CiA402 상태가 Enabled로 남아 다음 Enable에서 목표가 덮어써지는 문제를 발견했다. 어댑터 deactivate에서 Disable 전환을 완료한 뒤 목표를 복원하도록 수정하고 회귀 테스트를 추가했다.
- 전체 Docker 빌드: CTest 6/6, Python 56 통과·1 skip, Copley FMU 8/8 및 매핑/저장/IPC/PP 통합 검사 통과.
- `ethercat-device-simulator:rf014-verified` 생성. 운영 이미지 태그/컨테이너/버스/저장소는 변경하지 않았다.
- [보고서](Validation/RF-014/2026-11-05-pp-isolation/README.md). RF-014는 새 이미지 적용 후 Motion Server/Axis Panel 수동 회귀 확인만 남겨 진행 중으로 유지한다.


## 2026-11-05 RF-014 완료 및 변경사항 커밋

- 사용자가 새 이미지 적용과 Motion Server/Axis Panel 수동 테스트 완료·정상 동작을 확인했다.
- RF-014 최종 수동 회귀 항목을 완료하고 본문·RF 목록·프로젝트 계획·검증 보고서 상태를 정리했다. 합의 범위 잔여 검증 없음.
- 누적 매핑 오류/저장/IPC/PP·독립성 시험, Docker 검증 통합, F-KR 비활성화 목표 보존 수정과 문서를 함께 커밋한다.
- 검증 근거: 전체 이미지 빌드 CTest 6/6, Python 56 통과·1 skip, 실제 Copley FMU 8/8 및 통합 시험 통과, 이후 사용자 수동 정상 동작 확인. 문서 수정만으로 동일 시험을 재실행하지 않았다.

## 2026-11-05 RF-016 완료·RF-012 성능 비교

- 사용자 버스 해제/Panel 정지 및 native NIC 권한 설정 확인 후 격리 저장소로 시험했다.
- 2축(F-KR/Copley 각1)·4축(각2), Docker/native, 정지/PP 약30초씩 순서 반전2회. 측정 PDO120,307회 WKC 불일치0, Fault0, PP224편도 완료.
- 계측한 두 PC 시계 차이와 구간 경계 여유를 반영해 C++/Python 집계 창을 비교했다. 제품 코드 변경 없이 보고서·RF 상태를 갱신했다.
- RF-016 완료. RF-012는 Docker/native 비교 완료, 새 PC/동일 Edge 배치 잔여. 비RT 지터 원인 추가 조사 없음.
- 원래 운영4축 컨테이너를 같은 이미지로 재시작하고 healthy 확인. .env 해시 불변, 운영 저장소와 분리된 시험 저장소 사용. Motion Server는 사용자 재연결 대기.
- [보고서](Validation/RF-016/runtime-comparison-20261105/README.md). 2026-11-05 사용자 요청에 따라 결과·문서를 커밋/푸시 대상으로 정리했다.


## 2026-11-05 RF-015 보류

- 사용자가 다음 작업으로 제안한 RF-015를 보류했다. RF 본문과 목록 상태를 보류로 변경했다. 기존 모델 동작 및 구현 범위는 변경하지 않았다.


## 2026-11-25 — DT Demo 범위 반영 및 기존 문서 정합성 리뷰

- 사용자 업로드 Gap Analysis와 DT Demo 시스템 사양 v1.1을 기준으로 ADR-001~009, RF 목록/관련 RF, 프로젝트 계획과 README를 정리했다. Gap Analysis는 v0.2로 반영했다.
- Soft ESC 가상장치 책임과 Orchestrator의 DT/Sync·Pairing·State Alignment·Sequence·ROS2 책임을 구분했다. Omniverse는 항상 가상 피드백이며 내부 상태 덮어쓰기 API는 Demo에서 제외했다.
- RF-013은 Digital IO·Loader 설계, RF-015는 직선축 대조·검증으로 재개했다. Analog/IO-Link·회전 확장·NIC 추가 검증은 보류한다. 완료 RF는 다시 열지 않았다.
- RF-012 잔여 범위를 Edge #2 및 3축+IO 배포로 조정했다. 동일 Edge는 장기 옵션이고 RF-019/020은 Demo 선행 조건이 아니다.
- 다음 단계는 최신 Motion Server API·OD/PDO·IO 요구 대조 후 CPX 형번/모듈/밸브/채널/Loader 동작·장애 계약 확정이다.
- 문서만 수정. 코드·.env·저장 파라미터·실행 컨테이너를 변경하지 않았고 신규 물리 시험·커밋·푸시는 수행하지 않았다. 과거 검증 기록은 보존했다.

- 문서 확인: 변경 Markdown의 상대 링크 누락 없음, `git diff --check` 통과. RF 본문 상태 집계와 목록의 완료 12 / 진행 중 3 / 예정 6 일치.

## 2026-11-25 — 사용자 지적에 따른 문서 범위 정정

이전 정리에서 외부 Orchestrator 정책·전체 Demo 통합을 Soft ESC 계획/완료 기준으로 확대했다. 사용자 요청은 Demo 논의를 입력으로 Soft ESC 구현 범위·기능을 조정하는 것이므로 해당 확대를 정정했다.

- ADR-001/002/009를 Soft ESC 내부 구조·지원 기능·제외 기능 중심으로 재작성했다.
- RF-006~009는 기존 외부 연동 구상 이력으로 보존하며 Soft ESC 구현 목록에서 제외했다. 외부 프로젝트 진행 상태를 여기서 판정하지 않는다.
- RF-013/015/012의 완료 기준에서 외부 Alignment/Pairing/ROS2/전체 Demo 기능 검증을 제외하고 가상장치 SDO/PDO·동작·피드백·배포 검증으로 한정했다.
- 신규 Digital IO·Loader, 비-CiA402 공통 처리 확장, 기존 직선축 요구 대조·회귀가 실제 변경 범위다. 업로드 분석 자료는 입력 참조이며 ADR-009가 이 저장소 범위의 기준이다.
- 문서만 변경했으며 코드·운영 설정·컨테이너·외부 프로젝트는 수정하지 않았다.

## 2026-11-25 — 독립 Soft ESC 제품 정의 확정 및 문서 재정리

사용자 합의: Soft ESC는 FMU 또는 다른 형식의 동작 모델을 EtherCAT 장치 프로파일에 연결하는 독립 실행 패키지이며 CiA402 Drive와 EtherCAT Modular Device Profile 기반 Remote I/O를 모두 제품 범위로 한다. “첫 지원 대상”으로 제품 범위를 한정하지 않고 구현·검증 상태를 별도로 표시한다.

- README·ADR-001에 제품 정의와 외부 시스템 비의존성 명시. 장치 프로파일·제품 설명·어댑터·동작 모델 책임 분리.
- ADR-003/007의 미래 FMU·축 전용 설명을 기존 F-KR/Copley/Fault 구현 근거와 맞추고 IO 확장 지점을 구분. 동작 모델이 제공하는 상태 머신을 중복 구현하지 않는 원칙 유지.
- ADR-004/005/006/008 및 계획 문서에 독립 구성·저장·배포·프로파일별 진단 경계 반영. 기존 .env·저장 파일·코드 경로를 변경하지 않음.
- RF-013에 MDP 모듈 식별/구성·OD/PDO·모델 어댑터·채널 독립성·오류 처리를 명시. 실제 CPX 형번·모듈/채널·밸브/모델 계약은 아직 미결정이며 IO 코드 구현 완료로 표시하지 않음.
- DT Demo의 3축·Loader·Edge #2는 요구·시험 사례로 구분. 제품 전용 조건이나 외부 기능의 구현 책임으로 가져오지 않음.
- RF-006~009는 범위 외 참고 이력으로 분류. 제품 RF 17개(완료12/진행중3/예정2), 외부 이력4개. 기존 완료 RF/Validation 근거는 유지.
- 현재 로더의 cia402-drive 전용 검사와 기존 프로파일/어댑터/FMI 디렉터리를 읽기 확인. 이번 작업은 문서만 수정했으며 구현·실행/물리 시험·커밋·푸시는 수행하지 않음.

- 문서 검증: 변경 파일의 상대 링크/제목 앵커 및 저장소에서 변경 문서로 들어오는 앵커 확인, `git diff --check` 통과. 기존 완료 RF 12개의 완료 판정 유지와 제품/외부 이력 집계 일치 확인.

## 2026-11-25 — 결정 기록 접두어 ADR 전환 및 계획 분리

- 사용자 동의에 따라 결정 문서 접두어를 DT에서 ADR로 변경하고 Doc/Design 폴더는 유지했다. 번호 001~008은 기존 주제를 유지하고 제목·파일명·본문 참조·링크를 함께 변경했다.
- ADR-009에는 독립 Soft ESC 제품 범위와 외부 시스템 경계의 배경·결정·이유·영향을 기록했다. 기존 로드맵의 구현 현황 표·구조 변경 작업·Demo 사용 사례·다음 작업·미결정 항목은 project-plan.md로 이동했다. 각 작업의 완료 기준은 RF에 유지한다.
- Doc/Design/README.md에 ADR 목록과 ADR/계획/RF/검증/일지의 역할을 정리했다. 결정의 채택과 기능 구현 완료를 분리했다.
- README·RF·기존 검증 기록·작업 일지의 참조를 새 이름으로 연결했다. DT Demo 분석 자료의 명칭은 사용 사례이므로 유지했다.
- 기존 구현 내용·RF 완료 판정·시험 결과는 변경하지 않았으며 코드·운영 파일·컨테이너를 수정하거나 커밋·푸시하지 않았다.

## 2026-11-25 — RF-016 소스 이관 근거 위치 정리

- 설계 결정이 아닌 소스 출처·이관 경로·원본 SHA-256 기록을 Doc/Design에서 Doc/Validation/RF-016/source-provenance.json으로 이동했다.
- RF-016 본문과 과거 검증 기록의 링크를 수정했다. JSON 파일 전체 SHA-256이 이동 전후 동일함을 확인했다.
- 요구사항은 RF, 설계 결정은 ADR, 소스 이관 근거는 Validation으로 구분했다. 코드·운영 설정·검증 결과는 변경하지 않았다.

## 2026-11-25 — Remote I/O 1차 범위 확정

- 사용자 결정: CPX-AP-I, DI/DO/AI/AO 모두 포함. IO-Link는 1차 구현에서 제외.
- RF-013·프로젝트 계획·RF 목록·README·Demo 입력 분석 자료의 Analog 후속 분류를 대체했다.
- 모듈별 형번/슬롯/채널 수 및 AI/AO raw 자료형·단위·변환·허용 범위는 미결정으로 유지한다. 아날로그 모델 연결·변환·경계값 검증을 RF-013 완료 기준에 반영했다.
- Loader는 디지털 사용 사례이며 AI/AO 검증을 대신하지 않는다. 문서만 수정했고 코드·설정·운영 상태는 변경하지 않았다.

## 2026-11-25 — IO 구성·raw 표현·모델 binding 원칙 확정

- 기본 모듈 구성 DI8/DO8/AIO4:4와 모듈별 0-based 채널, ESI 기반 데이터 배치, 아날로그 signed 16-bit raw 및 어댑터 단위 변환 원칙을 반영했다.
- Motion Server parser/ESI layout 검사에서 축약형 `1:DI:8,2:DO:8,3:AIO:4:4` 통과. 전체 아날로그 모듈명 경로는 추가 출력 비트로 인한 18-bit 추론 오류를 확인했으며 서버를 수정하지 않고 기본 표기를 축약형으로 정했다. 물리 통신 시험은 아니다.
- 사용자 동의에 따라 모델 종류/인스턴스 구분, 다중 모델 연결, 채널별 binding·검증·단일 DI/AI writer, 미연결 DI=False/AI=0·DO/AO 보관과 자동 loopback 금지를 ADR-007/RF-013에 기록했다. 연결 모델 오류는 기본값으로 숨기지 않는다.
- 모델 인스턴스 선언/binding의 구체 .env 문법은 다음 논의이며 구현·운영 파일은 변경하지 않았다.

## 2026-11-25 — 모델 선언·채널 binding 환경 변수 문법 채택

- 사용자 동의: DEVICE_SIMULATOR_BEHAVIOUR_MODELS는 인스턴스 ID:모델 종류 목록, DEVICE_SIMULATOR_IO_<io_id>_BINDINGS는 슬롯:DI/DO/AI/AO:채널=인스턴스.입출력명 목록으로 정의한다.
- DO/AO는 모델 입력, DI/AI는 모델 출력이며 미연결은 항목 생략으로 표현한다. FMU 내부 변수명과 단위 변환은 모델별 어댑터 매핑 책임이다.
- 기존 AXIS_MODELS는 유지하고 우선 IO 연결에 적용한다. 예시 virtual_cylinder/analog_test와 변수명은 모델 계약 설명용이며 구현 완료 또는 등록된 모델로 표시하지 않았다.
- ADR-005/007·RF-013·프로젝트 계획·입력 분석 자료의 미확정 문법 표현을 갱신했다. 실제 모델 동작·변수/파라미터 계약은 다음 논의 대상이다.
- 문서만 수정했으며 운영 .env·코드·컨테이너는 변경하지 않았다.

## 2026-11-25 — virtual_cylinder 기능 계약 채택

- 사용자 동의로 범용 왕복 실린더 모델의 bool 입력 extend/retract, 출력 extended/retracted를 확정했다.
- OFF/OFF 정지, 단일 방향 ON 시 끝단까지 일정 속도 이동, 정상 이동 중 방향 반전, 끝단 유지, 중간 위치 두 센서 OFF를 적용한다.
- ON/ON은 정지·진단이며 두 입력 OFF 확인 후 새 유효 명령으로 재개한다. 기본 초기 위치는 후진 끝단, 전진/후진 시간은 각 1초이며 모델 파라미터로 분리한다.
- 내부 위치 0..1은 센서 계산에 사용하고 별도 EtherCAT 위치 채널을 추가하지 않는다. 재시작 시 설정 초기 위치를 사용하며 이전 위치·진행 명령은 복원하지 않는다.
- RF-013·ADR-005·프로젝트 계획·입력 분석 자료의 확정/미결정 항목을 정리했다. 아날로그 시험 모델, 파라미터 설정/저장, IO 진단 상세가 다음 설계 대상이다. 구현·물리 시험·커밋/푸시는 수행하지 않았다.

## 2026-11-25 — Playground 실린더 FMU Linux 검증

- 사용자가 내보낸 FMI 3.0 Co-Simulation 실린더 FMU를 수정 없이 Edge-ubuntu에서 실행했다. Linux/Windows x86-64 및 WebAssembly 바이너리와 외부 Boolean 입력 2개를 확인했다.
- Linux에서 100mm 왕복(8ms/1ms), 50mm 스트로크 변경, 무공압, 명시적 Event Mode/Early Return의 5개 오프라인 시험을 통과했다. 생성·초기화·계산·종료·해제를 모두 확인했다.
- FMPy 0.3.26의 고수준 Event Mode 경로에서 Boolean 입력 호출 순서 문제가 발생했다. 표준 상태 전이에 맞춘 시험기에서 통과했으며 FMU 자체는 수정하지 않았다. 기본 Co-Simulation 경로도 통과했다.
- [검증 보고서](Validation/Pneumatic-Cylinder-Web-FMU-20261125.md)와 결과 JSON 및 scripts/linux/test-pneumatic-fmi3.py를 추가했다. FMU는 model_artifacts/SoftESCDoubleActingCylinder-fmi3-web.fmu에 보관했다.
- Soft ESC/IO 어댑터 연결이나 실시간 검증은 아니다. 운영 컨테이너·.env·장치 상태를 변경하지 않았다. 두 입력 OFF 시 방향을 유지하는 밸브 모델이므로 기존 단순 실린더의 OFF/OFF 정지 계약과 구분한다.

## 2026-11-25 — 공압 실린더 FMU 재사용 결정·소스와 검증 문서 정리

- 사용자 결정에 따라 검증한 SoftESCDoubleActingCylinder FMI 3.0 FMU를 IO 연결용 동작 모델로 사용한다. Linux 오프라인 검증 완료와 IO 어댑터/MDP·물리 통신 미완료를 구분했다.
- RF-013·ADR-005/007·프로젝트 계획·RF 목록·README·입력 분석 자료의 기존 일정 속도/OFF 정지 계약을 FMU의 메모리 밸브 방향 유지 동작으로 대체했다. 이전 결정은 위 작업 일지에 이력으로 유지한다.
- Windows에서 준비한 Modelica 소스·고정 원본 정보·Windows 빌드/시험 코드·검증 보고서를 Linux 기준 저장소에 반영했다. --browser-only로 Linux에서도 컴파일러 없이 웹용 단일 소스를 재생성할 수 있다.
- FMU 바이너리는 기존 정책대로 model_artifacts에 보관하고 Git에는 소스·재현 절차·해시·검증 결과를 기록한다. 런타임 코드·운영 .env·컨테이너는 변경하지 않았다.
- 남은 일: 실제 FMU 모델 등록/설정·IO 어댑터·DO/DI 연결, AI/AO 계약, 상충 입력·Host/버스 장애·복구와 혼합 물리 통신 검증. RF-013은 진행 중으로 유지한다.

## 2026-11-26 — 폴더 역할 확정과 재구조화

- ADR-010에 실행 코드·모델 원본·FMU·시험 결과·캐시·영구 상태의 역할과 Git/정리 기준을 기록했다.
- motor_controller/copley, pneumatic_cylinder/double_acting으로 원본을 분류하고 모델 빌드와 검증 스크립트를 역할별로 이동했다.
- Copley 빌드 원본 정보는 upstream.json으로 분리하고 Docker COPY/빌드 경로 및 활성 문서 참조를 갱신했다.
- 과거 시험 보고서의 경로는 실행 당시 이력으로 보존한다. 최신 명령은 scripts/README와 ADR-010을 따른다.
- Windows 과거 체크아웃은 외부 보관하고 Linux 기준으로 재구성한다. 운영 컨테이너·.env·state는 변경하지 않는다.

- 재구조화 검증 완료: [결과](Validation/Project-Layout-20261126.md). Docker/CTest 6개·Python 57개(1 skip)·Copley 8개·실린더 Linux 5개/Windows 4개 통과. 운영 서비스는 유지했다.

## 2026-11-26 — 실린더 설정 분류·상충 입력 책임·FMU 개선 분리

- RF-021을 예정으로 등록했다. 정격 유량을 FMU 외부 동작 모델 설정으로 노출하고 인스턴스별 적용·재Export·검증하는 후속 작업이다. 실제 유량은 내부 계산 결과와 구분한다.
- RF-013은 기존 검증 FMI 3.0 FMU로 IO 연동을 계속하며 RF-021 완료를 기다리지 않는다.
- 두 명령 입력은 모두 ON인 경우까지 그대로 전달한다. 상충 진단·우선순위·인터록은 어댑터에 추가하지 않고 상위 애플리케이션 책임으로 확정했다. 실행/연결 오류 처리는 유지한다.
- 동작 모델 설정·외부 운전 조건·초기 조건·상태/출력을 구분했다. 공급압/외력의 tunable 표시는 확인했으나 실행 중 변경은 미검증이다. 설정 저장 방식은 아직 확정하지 않았다.
- RF 목록·RF-013·ADR-007·프로젝트 계획·모델 README를 일치시켰다. 이번 변경은 문서만이며 FMU·운영 설정·컨테이너는 변경하지 않았다.

## 2026-11-26 — RF-013 동작 모델 실행 구성 관리 확정

- 사용자 동의에 따라 동작 모델 설정·고정 운전 조건·초기 조건을 인스턴스별 `.env`에서 관리하도록 RF-013에 반영했다. OD 장치 파라미터 저장과 분리하고 `state`에 중복 저장하지 않는다.
- 초기화 전 적용·생략 시 FMU 기본값·잘못된 설정 시작 거부·재시작 시 적용·이전 운전 상태 자동 복원 없음 원칙을 확정했다.
- 인스턴스별 CONFIG/CONDITIONS/INITIAL 키와 pneumatic_double_acting 모델 종류는 문법 제안으로 기록했다. 아직 채택/구현하지 않았으며 운영 `.env`나 실행 코드는 변경하지 않았다.

## 2026-11-26 — 모델 프리셋과 INSTANCE_CONFIG 확정

- 모델 종류·재사용 특성은 model_presets JSON, 운전 조건·초기 조건은 인스턴스별 .env INSTANCE_CONFIG로 분리했다. 앞선 전체 .env/세 그룹 제안을 대체한다.
- BEHAVIOUR_MODELS는 인스턴스 ID:프리셋 ID로 확정했다. 프리셋의 model이 종류를 선택하며 같은 프리셋의 각 실행 상태는 독립적이다.
- 기본 cylinder_100mm JSON과 폴더 설명을 추가하고 RF-013·ADR-005/010·프로젝트 계획을 정합화했다. 설정 읽기/모델 등록/Docker 기능은 아직 구현하지 않았다.
- 기존 .env·state·컨테이너는 변경하지 않았다. 정격 유량 외부 설정은 RF-021 후속이다.

## 2026-11-26 — RF-013 버스 상태별 모델 계산 정책 확정

- Simulator 시작은 초기화만 수행하고 PRE-OP/SAFE-OP에서는 DO/AO를 모델에 적용하지 않으며 계산을 정지한다. OP의 첫 유효 출력 후 계산을 시작한다.
- OP 이탈/통신 상실 감지 시 마지막 입력·모델 상태를 보관하고 모델 시간을 일시정지한다. 재진입 시 새 유효 출력 후 재개하며 중단된 실제 시간을 몰아서 계산하지 않는다.
- 판단 근거는 Slave 상태·출력 유효성·watchdog이며 단일 지연 프레임으로 단절을 단정하지 않는다. 명령 입력의 강제 OFF/어댑터 상충 진단은 추가하지 않는다.
- 공통 모델 실행부의 IO 모델 수명주기 계약이며 기존 축 정책을 변경한 것은 아니다. 모델/Host 실패의 자동 복구와 구분한다.
- 다음 결정은 일시정지/모델 실패 시 DI/AI 값과 유효성·진단 표현이다. 이번에는 문서만 변경했으며 런타임/운영 컨테이너는 변경하지 않았다.

## 2026-11-26 — RF-013 DI/AI 유효성 정책·CPX 진단 경로 조사

- 마지막 정상 DI/AI 값 유지와 초기/정상/일시정지/갱신 불가 상태 구분을 RF-013에 반영했다. 강제 0/OFF로 고장을 감추지 않고 새 계산 성공 후 정상 전환한다.
- Linux Motion Server ba1bab8 및 선택 CPX ESI를 정적 확인했다. 0x6102/0x1AF1 진단 구조, 추가 TxPDO 거부, 수동 SDO 경로 및 자동 IO Diagnostic 부재를 확인했다.
- [조사 기록](Validation/CPX-Diagnostic-Path-20261126.md)에 근거와 Motion Server TD용 개선 항목을 분리했다. 기존 서버 DEC-020/RF-012에 연계한다.
- Soft ESC는 진단 제공, 서버는 수집·해석·유효성/API/화면 전달 책임으로 제안한다. Category 비트/코드 투영은 아직 미확정이다.
- 이번 변경은 문서뿐이다. Motion Server 파일·운영 컨테이너·버스·축에는 변경/명령을 수행하지 않았다.

## 2026-11-26 — RF-013 모델 장애 영향 범위·복구 확정

- 특정 모델 계산 오류/잘못된 출력은 해당 모델과 연결 채널에 한정하고 마지막 정상값/진단을 유지한다. 정상 모델은 계산을 계속한다.
- 공용 프로세스 종료·응답 지연·네이티브 충돌은 같은 프로세스 전체 모델에 영향을 주는 Host 장애로 처리하고 EtherCAT Slave는 유지한다.
- 일반 버스 일시정지의 자동 재개와 장애 복구를 구분한다. 모델/Host 장애는 OP 재진입으로 해제하지 않으며 현재 복구는 수동 Docker 재시작이다.
- RF-013 본문·남은 설계 항목·검증 기준을 갱신했다. 실행 코드/운영 환경은 변경하지 않았으며 다음 논의는 AI/AO 모델 연결과 변환 계약이다.

## 2026-11-26 — 1:1 binding·실린더 DO/DI 전용 연결 확정

- IO 채널과 모델 신호의 1:1 연결만 지원한다. 전체 binding에서 채널 키와 인스턴스 신호 키를 각각 검사해 같은 행 중복·분배·병합 연결을 시작 오류로 처리한다. AI/AO에도 동일 적용한다.
- 실린더는 전진/후진 DO 2개, 끝단 센서 DI 2개만 연결한다. 위치·압력 등 AI 노출과 실린더 AO 연결 제안은 채택하지 않는다. 일반 AI/AO 지원은 RF-013에서 별도로 유지한다.
- RF-013 본문·검증 기준, ADR-005/007 및 모델 README를 정합화했다. 실행 코드와 운영 설정은 변경하지 않았다.

## 2026-11-26 — 여러 IO station 연결·입력 station 기준 계산 확정

- 모델의 DO/AO 입력과 DI/AI 결과를 여러 station에 나눠 연결하도록 허용한다. 같은 station 제한 제안은 채택하지 않았다. 전역 채널/모델 신호 1:1 규칙은 유지한다.
- 모든 입력 station의 OP·유효 출력 조건으로 계산을 허용하고 하나라도 상실하면 모델을 일시정지한다. 모두 회복하고 각 새 유효 입력 확보 후 재개한다.
- 출력 전용 station 이탈은 모델 계산을 중단하지 않는다. 모델 상태와 결과 전달 경로를 구분하며, 모델 장애는 연결 station들에 영향을 투영한다.
- RF-013 계산표·유효성표·검증 기준과 ADR-005/007을 맞췄다. 여러 station의 입력 스냅샷/계산 주기는 다음 논의 대상으로 명시했다. 코드/운영 환경은 변경하지 않았다.

## 2026-11-26 — RF-013 입력 스냅샷·IO 모델 8ms 고정 주기 확정

- station별 최신 유효 출력을 보관하고 모델 계산 시작 시 필요한 입력 전체를 스냅샷으로 적용한다. 계산 중 도착한 입력은 다음 계산에 적용한다.
- IO 동작 모델은 고정 8ms 주기에 한 번 계산하며 프레임/연결 수로 시간이 가속되지 않도록 한다. EtherCAT 전송과 모델 계산 주기를 분리하고 기존 축 주기는 유지한다.
- 스냅샷은 동일 Master 주기 입력이나 모든 짧은 펄스 포착을 보장하지 않음을 명시했다. 계산 지연 처리/장애 판정은 다음 논의 대상으로 남겼다.
- RF-013 본문·잔여 설계·검증 기준 및 ADR-007을 갱신했다. 이번 변경은 문서뿐이며 운영 설정·코드·컨테이너는 변경하지 않았다.

## 2026-11-26 — RF-013 계산 지연 정책 확정

- 계산 지연에도 FMU 단계는 8ms로 유지한다. 놓친 계산 요청을 누적/중첩하거나 따라잡기 계산을 하지 않는다.
- 제한시간 이내 정상 완료는 결과를 반영하고 계산 시간·주기 초과·모델 시간 지연을 계측한다. 단일 8ms 초과는 Fault로 처리하지 않는다.
- 응답 제한시간 초과는 기존 Host 장애·Slave 유지·마지막 정상 IO 값 유지·수동 재시작 복구 정책을 따른다. 늦은 응답으로 장애를 자동 해제하지 않는다.
- RF-013 본문·검증 기준과 ADR-007을 맞췄다. 문서만 갱신했으며 실행 코드·운영 환경은 변경하지 않았다.

## 2026-11-26 — 실린더 필수 입력 연결 정책 확정

- 전진/후진 두 모델 입력 모두 연결돼야 station 조건을 확인하고 계산한다. 하나만 연결하거나 모두 미연결이면 초기화 후 실행 대기하며 계산하지 않는다.
- 연결 미완료는 모델 고장과 구분한다. 미연결 명령을 OFF로 보충하는 제안은 채택하지 않았다. 센서 출력은 선택 연결로 유지한다.
- RF-013 본문·잔여 항목·검증 기준과 ADR-007을 갱신했다. 다음 논의는 별도 AI/AO 시험 동작 모델이다. 실행 코드는 변경하지 않았다.

## 2026-11-26 — 아날로그 순수 지연 FMU 계약 확정

- AO command → 프리셋 지연 → AI feedback으로 같은 signed 16-bit raw 값을 반환하는 순수 지연 FMU를 논의 대상으로 확정했다. 물리 단위/스케일 변환은 없고 초기 출력은 0이다.
- 8ms 입력 스냅샷 이력을 보관하여 각 값을 순서대로 지연 출력한다. 새 입력이 지연을 다시 시작하지 않는다. 비배수 지연은 설정 시간보다 이르지 않은 첫 계산 시점, 0 지연은 같은 단계에 출력한다.
- 일시정지 시 모델 시간/버퍼 유지, 재개 시 이어서 처리, Simulator 재시작 시 버퍼 삭제/출력 0을 확정했다. 기본 지연 100ms는 채택된 값이 아니다.
- RF-013과 ADR-005/007을 정합화했다. 사용자는 구현이 아닌 아이디어/계약 논의를 요청했으며 이번에도 FMU 생성·빌드·실행 코드 변경은 수행하지 않았다.

## 2026-11-26 — RF-013 1차 검증 구성·합격 기준 확정

- 가상 CPX station 2대·실린더 2개·아날로그 지연 FMU 2개의 1차 검증 구성을 반영했다.
- station 간 분산 연결, 실린더 필수 입력/독립 왕복, 아날로그 raw 값 보존/지연 0·16·20ms/버퍼 독립, 입력·출력 station 이탈, 모델/Host 장애 및 수동 재시작 합격 기준을 표로 정리했다.
- 지연 판정은 모델 시간 기준, WKC는 실제 매핑으로 산출한다. 실제 시간의 8ms 마감 보장이나 새로운 장시간 기준은 추가하지 않았다. RF 전체의 기존 축/혼합 회귀 기준은 유지한다.
- 남은 사항을 정책 결정(지연 모델 연결/설정, IO OD 저장, CPX 진단 대응)과 코드·ESI 대조/패키징/제작 방법 조사로 구분했다. Motion Server 구현은 외부 작업으로 유지한다.
- 이번 요청은 문서화와 미결 항목 정리이며 구현·FMU 제작·물리 시험은 수행하지 않았다.
## 2026-11-26 — RF-013 지연 FMU 연결·설정 확정

- analog_delay의 command(AO)는 필수, feedback(AI)은 선택으로 확정했다. 입력 미연결은 초기화 후 대기하며 입력 station의 OP·새 유효 출력 후 계산한다.
- 프리셋 config.delay_seconds는 초 단위, 기본 0.016, 허용 범위 0~10초다. 비유한/비숫자/범위 밖 값은 시작 오류로 처리한다. 초기 출력은 0이며 별도 INSTANCE_CONFIG 없이 재시작 때 버퍼를 초기화한다.
- RF-013에 JSON/.env 설계 예시와 검증 기준을 추가하고 해당 항목을 미결 목록에서 제거했다. FMU·코드·운영 설정은 변경하지 않았다.

- CPX OD 지원 범위·진단 대응 제안과 27F1/F030 의미 대조 결과를 기존 CPX 조사 기록에 추가했다. 아직 정책 확정/구현한 것은 아니며 Motion Server 수정은 별도다.

## 2026-11-26 — 모델 내부 진단과 CPX 장치 진단 분리 확정

- 모델 계산 실패·잘못된 출력·Host 종료/IPC timeout은 내부 Diagnostic/로그로 유지하고 CPX OD/PDO·Error register·이력·Emergency로 전달하지 않기로 확정했다. 앞선 Software/Misc 및 채널 오류 매핑 논의를 대체한다.
- 모델 계산 중단·마지막 정상값 유지·정상 모델 계속 실행·Slave 유지·수동 Docker 복구는 유지한다. 기존 축 Fault/Reset 계약은 변경하지 않는다.
- 정상 WKC/CPX health는 모델 정상 보증이 아니다. 별도 경로 전에는 내부 로그로 확인하고 향후 상위 애플리케이션에서 모델 상태를 수집한다. Omniverse/API 구현은 후속이다.
- RF-013·ADR-007·프로젝트 계획·CPX 조사 기록 및 검증 기준을 정합화했다. 기존 작업 일지의 과거 제안은 이 결정으로 대체되며 이력 자체는 보존한다.
- 0x27F1 API 정합성은 사용자 등록 Motion Server TD-044로 추적한다. 다음 논의는 CPX 자체 OD·모듈 파라미터/저장·장치 진단 지원 범위다. 이번 변경은 문서뿐이다.

## 2026-11-26 — CPX 고정 PDO·매핑 읽기 전용 확정

- CPX는 .env 모듈 구성·선택 ESI로 시작 시 고정 PDO를 생성하며 mapping/assignment 개별 SDO 읽기만 지원한다. PRE-OP를 포함한 쓰기·동일값 재설정·clear는 정상 Abort로 거부한다.
- CPX 매핑 저장/복원·별도 PDO 설정은 제외하고 구성 변경은 재시작·Master 재검색으로 적용한다. F030 모듈 목록 검증은 유지하며 매핑 변경으로 해석하지 않는다.
- 초기화에 불필요한 모듈 설정·AP 접근·27F1 저장은 1차에서 제외한다. 기존 축 RF-014 동적 매핑/저장·모델 프리셋 정책은 유지한다.
- RF-013·ADR-005/007·프로젝트 계획·CPX 조사 기록과 검증 기준을 정합화했다. CPX 자체 진단 OD의 최소 제공 범위가 다음 결정 항목이다. 코드/운영 환경은 변경하지 않았다.

## 2026-11-26 — CPX 기본 오류 상태 읽기만 지원 확정

- CPX 기본 오류 상태 OD 개별 읽기만 지원하고 진단 PDO·진단 이력·Emergency 전송은 1차에서 제외했다. 1001/6102 기준 실제 제공 상태·자료형을 구현 지원표로 구체화한다.
- 모델 오류는 내부 Diagnostic/로그에 유지하고 CPX로 전달하지 않는다. SDO Abort/AL 오류 처리와 내부 기록은 유지한다.
- RF-013·CPX 조사 기록·검증 기준을 정합화했다. 추가 필수 사용자 결정은 없으며 OD/배치/실행 경계·패키징·시험 fixture 구체화를 구현 준비로 분류했다.
- 문서만 변경했으며 코드·운영 컨테이너·FMU는 변경하지 않았다.

## 2026-11-26 — RF-013 설계 정리·구현 순서 확정

- RF-013 상단에 설계 합의 완료/구현 준비와 미완료 항목을 명시했다. CPX 기본 Slave → IO 실행/연결 → 동작 모델/패키징 → 통합 검증 순서를 확정했다.
- 오늘 합의한 IO 연결·프리셋·8ms 실행·지연 FMU·고정 PDO·최소 진단 계약과 관련 문서/RF-021을 함께 정리해 커밋한다. 새 지연 FMU와 IO 실행 코드는 아직 구현하지 않았다.
- 기존 무관한 untracked 코드/시험/백업 파일은 커밋 대상에서 제외한다. 문서 링크·형식 및 프리셋 JSON 구문을 확인한다.

## 2026-11-26 — RF-013 리뷰 반영, AIO 공급 비트 별도 논의

- 입력 station 조건 상실 시 새 계산 금지·진행 중 한 단계 정상 완료의 상태/IO 수락 후 일시정지를 명시했다. 실패/timeout 및 늦은 응답 처리는 기존 장애 정책을 유지한다.
- 지연 모델의 입력 적용 t/단계 종료 t+8ms/출력 게시 기준을 명시했다. t=0 샘플의 D=0/16/20ms 첫 완료 출력 시각은 8/16/24ms이며 0 지연에 추가 버퍼를 넣지 않는다.
- 이전 입출력명/저장 스키마 미결정 문구를 확정 계약 참조로 수정하고 공통 FMI 실행기의 초기화 완료 전 설정 전달 확장·Copley 회귀를 구현/검증 목록에 추가했다.
- AIO 공급 출력 4비트 처리는 사용자가 추가 논의를 요청하여 미확정으로 유지했다. 코드/운영 설정은 변경하지 않았다.

## 2026-11-26 — AIO 9바이트 PDO 유지·공급 전원 모델링 제외 확정

- AIO RxPDO의 AO 4채널 8바이트 + 공급 출력 4비트 + padding 4비트 배치를 유지한다. 후속 모듈 offset은 전체 9바이트 기준이다.
- 공급 전원 제어·By process data 설정은 모델링하지 않으며 공급 비트를 binding/모델 Enable/IO 차단/전원 진단 조건으로 사용하지 않는다.
- RF-013·ADR-007 및 검증 기준에 반영하고 AIO 미결 문구를 제거했다. 이전 리뷰 보완(진행 중 단계 정지 경계·지연 시간 기준·FMI 초기화 전 설정 전달)과 함께 문서만 커밋한다.

## 2026-11-26 — RF-013 1~3단계 구현·검증

- 사용자 승인 범위를 설정/CPX 프로파일 → 기본 Slave 통신 → IO 실행/연결의 3단계로 문서화하고 연속 구현했다. 실제 실린더/지연 FMU 어댑터는 4단계로 남겼다.
- CPX 최소 OD·F030/F050·고정 bit PDO·읽기 전용 mapping/assignment, 혼합 BUS·독립 프리셋·전역 1:1 binding, 8ms 모델 실행·station 정지/재개·모델 오류/Host timeout 분리를 구현했다. 동작 모델 오류는 CPX 진단으로 전달하지 않는다.
- Python 77 tests(기존 조건부 1개 skip), CTest 6개, KickCAT CPX wire/ESC 및 실제 Unix IPC 연결, F-KR/Copley 4축 동적 매핑/저장/장애 회귀, Docker build 검증 통과.
- 실제 CMMT/CPX 뒤의 가상 CPX 2 station을 OP로 시험했다. 최종 이미지 5초 570회 WKC 6/6, Model Host SIGKILL 후 3초 340회 WKC 6/6. signed AO와 9byte AIO 배치·기본 오류 OD 유지 확인. 실축 Enable/이동 없음.
- 시험용 컨테이너 제거 후 기존 Simulator 세션을 재시작했다. 원래 .env·state·운영 이미지 태그는 유지했으며 신규 이미지는 ethercat-device-simulator:rf013이다. Motion Server는 미실행 상태였고 시험 master는 PRE-OP로 종료했다.
- 세부 근거/재현/남은 범위는 [검증 보고서](Validation/RF-013-stage1-3-20261126.md). RF-013 전체 완료 처리 및 커밋/푸시는 이번 요청에 포함하지 않았다.

## 2026-11-26 — RF-013 1~3단계 push 및 4단계 완료

- 1~3단계를 c729f04 (Implement RF-013 CPX slave and independent IO runtime)로 커밋하고 GitHub main에 push했다. Linux의 GitHub DNS 문제로 동일 커밋을 bundle로 Windows에 전달해 push하고 원격 SHA를 확인했다.
- 공통 FMI 초기화 설정, 실제 실린더 어댑터, raw Int16 순수 지연 FMU, 프리셋·artifact 등록·Docker 패키징을 구현했다.
- 단위 78개(1 skip), CTest 6개, 실제 IO FMU 10개, 실제 Copley 8개 및 4축 매핑/IPC 회귀를 통과했다. 배포용 runtime 이미지에서도 실제 IO FMU 10개와 4모델 초기화 검증을 통과했다.
- [4단계 검증 결과](Validation/RF-013-stage4-20261126.md)에 산출물·hash·재현 명령·한계를 기록했다. RF-013은 진행 중이며 전체 혼합 물리 검증은 5단계다.

## 2026-11-26 — 축 ID로 파라미터·PDO 저장 키 통일

- AXIS_PARAMETER_SETS/internal parameter_set을 제거하고 파라미터 경로를 state/<축 ID>.json으로 변경했다. 기존 PDO 매핑 파일은 같은 축 ID를 이미 사용하므로 그대로 유지했다.
- Simulator 정지·전체 백업 후 cmmt-0/1, copley-2/3을 virtual-axis-0~3으로 이관했다. schema 백업도 이름을 맞췄으며 파라미터 내용과 PDO 파일은 byte 단위로 동일하다.
- 설정·저장·복원·강제 종료 경계 29개, unit 78개(1 skip), 실제 IO/Copley FMU 10/8개와 C++/매핑/IPC 회귀 통과. 새 Docker 이미지 validate 및 healthy 재기동, 실제 저장 파일 유지까지 확인했다.
- [검증 기록](Validation/Axis-ID-Storage-20261126.md). 기존 4축 구성을 복구했으며 RF-013 5단계 물리 IO 시험은 아직 진행하지 않았다.

## 2026-11-26 — AXIS_NAMES 명칭과 설정 주석

- 사용자 결정에 따라 외부 설정 키 AXIS_IDS를 AXIS_NAMES로 변경했다. 내부 id 및 고유 이름 값, 저장 파일 연결은 유지한다.
- 사용자가 재배열한 Linux .env 순서를 유지하고 해당 설정 바로 위에 고유 이름·Slave 번호·파라미터/PDO 저장 키·이름 변경 시 새 장치 취급을 설명하는 주석을 추가했다. .env.example에도 동일하게 반영했다.
- 변경 전후 해석된 전체 구성 객체가 동일함을 대조했다. 설정·저장·Docker 스크립트·IO 회귀 54개 통과. 구 AXIS_IDS 키는 설정 오류로 처리한다.
- 설정 설명 주석은 사용자 요청에 따라 영어로 작성했다. 새 이미지 axis-names-20261126 빌드의 unit/FMU/매핑 회귀 통과 후 :dev로 적용했고 운영 저장소 validate 및 healthy 재기동을 확인했다.

## 2026-11-26 — IO 모델 설정 이름·그룹 통합

- BEHAVIOUR_MODELS를 IO_MODELS로, MODEL_<id>_INSTANCE_CONFIG를 IO_MODEL_INSTANCES 한 목록으로 통합했다. 인스턴스:항목:값으로 그룹을 시작하고 쉼표로 항목/그룹을 구분한다.
- 사용자가 수정한 Linux .env를 다시 읽고 해당 키/블록만 변경했다. BUS·축·IO 모듈·모델 값과 순서는 유지했으며 기존 해석 결과와 동일함을 확인했다. 채널 binding은 사용자가 아직 추가하지 않은 상태로 유지했다.
- 그룹 독립성·생략 기본값·중복/잘못된 형식·미선언/미지원 설정·구 키 거부 및 실제 IO FMU를 포함한 44개 회귀 통과. 운영 설정 주석은 영어로 유지했다.
- CPX 설정을 일반 Docker 실행 스크립트로 읽을 때 device_descriptions import가 실패하던 문제를 함께 수정하고, 다른 작업 디렉터리·PYTHONPATH 없는 환경의 회귀를 추가했다. 최종 관련 시험 45개, 배포 runtime 이미지 실제 IO FMU 10개 통과. io-model-keys-20261126 이미지를 :dev로 지정했으며 실행 중 컨테이너 교체는 이번 설정 편집에서 수행하지 않았다.

## 2026-11-26 — RF-013 실린더 수동 완료 및 아날로그 수동 생략

- 사용자가 Motion Server 버스 연결·초기화와 실린더 수동 테스트 완료를 확인했다. 일반 IO 명령→FMU→DI 경로의 수동 합격으로 반영했다.
- 사용자가 아날로그 수동 시험 생략을 결정했다. 실제 FMU 오프라인/Docker 시험을 수용하고, 물리 AO→FMU→AI 전체 왕복은 미검증 한계로 명시하되 완료 필수 시험으로 다시 요구하지 않는다.
- 기존 검증 자료와 테스트를 대조해 AI/AO 계약과 짧은 계산 지연의 완료 근거를 반영했다. 잔여는 현재 혼합 운전 계측, 장애/재시작 복구, CPX 구성 변경/재검색, 일부 자동 경계 검증으로 정리했다.
- [5단계 현황](Validation/RF-013-stage5-20261126.md). RF-013은 진행 중 유지. 이번 문서 작업에서 실행 환경 변경·추가 장애 주입은 하지 않았다.


## 2026-11-26 — RF-013 자동 경계 시험 세 묶음

- 실제 아날로그 FMU command 미연결/feedback 선택, 일시정지·재개/모델 Fault/Host timeout의 값 유지·내부 상태, CPX 기본 오류 OD 쓰기 거부·모델 오류 분리·Emergency 미전송을 직접 시험했다.
- IO 단위+실제 FMU 35개 통과, 전체 단위 88개 통과/1개 환경 생략, 별도 Docker 실제 FMU 12개 통과. KickCAT 2 station의 모델 미연결/연결 두 구성에서 mailbox/OP/bit-PDO/BRD WKC 시험 통과.
- 제품 코드·운영 컨테이너·NIC·Motion Server는 변경하지 않았다. 오류 주입/내부 관측은 시험 전용으로 추가했다.
- 사용자 결정: 내부 진단에 station·모듈·채널 목록은 불필요. 모델 ID/Host 범위와 복구 필요 여부를 유지한다. 현행 모델 실행 오류→CPX 진단 미전달 경계와 자동 시험 결과를 구분해 기록했다.
- RF-013 진행 중 유지. 혼합 운전 계측·Host 장애/재시작 복구·CPX 재구성/재검색이 남는다. [검증 보고서](Validation/RF-013-boundaries-20261126.md).

- 추가 재확인: DO→DI 동작 완료 타임아웃은 상위 애플리케이션 책임이다. 내부 FMU 실행 오류/제한시간과 구분하며 CPX 오류 전달을 추가하지 않는다.


## 2026-11-26 — RF-013 현재 혼합 운전 계측

- 사용자가 준비한 가상축 상태를 유지하고 단일 클라이언트로 가상 F-KR/Copley 4축·실린더 2개를 60.531초간 각각 15회 왕복. WKC 상태 조회 1,171회 모두 24/24, invalid/Fault 피드백·Simulator Diagnostic·IPC 오류 관측 0.
- 설정 주기 4ms, Simulator 프레임 간격 평균 3.958ms/최대 10.036ms(8ms 초과 2건). 실시간 보증이나 모든 프레임 WKC 무손실 주장과 구분한다.
- 시작 위치·profile·DO/AO·실린더 센서 상태 복원, 정지·Enable 유지 및 조작권 해제 확인. 실제 축에는 이동 명령을 보내지 않았다.
- 사용자 추가 허용: 필요시 실축 이동 범위 0~80mm. 현재 실축 위치는 약 147.841mm이므로 향후 시험 전 좌표/접근 절차를 확인해야 하며 이번에는 추가 이동하지 않았다.
- 사전 이동 거부 시도와 성공 시험을 분리 기록. RF-013 진행 중 유지, Host 장애/복구와 CPX 재구성/재검색이 남음. [보고서](Validation/RF-013-mixed-operation-20261126.md).


## 2026-11-26 — RF-013 혼합 Host 장애·복구

- SIGSTOP/SIGKILL 각 약 5초, 각 97개 WKC 표본 24/24. Slave 동일 PID 유지, 마지막 DI/AI 유지, 새 DO 수신·CPX 진단 SDO·축 Fault SDO 응답 확인. SIGCONT와 축 Reset으로 Host Fault는 해제되지 않았다.
- Docker 재시작·버스 재연결로 가상축 위치 0/Disable·실린더 초기 센서·저장 파라미터 복구. 실제 축의 재연결 통신 오류 0x8188은 Fault Reset으로 해제했으며 이동/Enable은 하지 않았다.
- 파라미터 파일 불변, mapping 내용 불변 및 revision/checksum 17→18→19 갱신 검증. 실행 중 미저장 Axis 1 velocity 200은 저장값 300으로 복원됐다.
- 최종 실린더 왕복·SDO 0x6081 4축 읽기·WKC 24/24 확인, DO OFF·조작권 해제. RF-013 진행 중 유지, CPX 재구성·재검색만 남음. [결과](Validation/RF-013-host-recovery-20261126.md).


## 2026-11-26 — RF-013 CPX 재구성·재검색 및 완료

- 가상 io1 슬롯4 DO8 추가 → 출력 10→11바이트·F030/F050/assignment·DO0/7 PDO→SDO 값 확인. WKC 조회 69회 모두 24/24.
- Simulator .env 원본 바이트 복원 및 기존 Master 환경으로 재기동. 원래 입력9/출력10 배치·모듈/assignment·WKC24 확인. 전체 축 정지/Disable·조작권 해제, 가상축 위치0.
- Motion Server는 기존 환경변수로 모듈 구성이 고정되어 프로세스 재시작했다. 파일 설정/제품 코드는 변경하지 않았고 복원 서버는 백그라운드 실행 중이다.
- RF-013 합의 범위 완료 처리. 아날로그 수동/물리 FMU 왕복 생략 한계와 기존 제외 범위를 유지했다. RF 목록/계획/README의 오래된 미구현 표시도 갱신했다. [최종 시험](Validation/RF-013-reconfiguration-20261126.md).

## 2026-11-26 — RF-022 F-KR CMMT FMU 전환 등록

- 사용자 동의로 드라이브 운전 로직을 포함한 F-KR CMMT 동작 모델 FMU 전환을 RF-022 예정으로 등록했다.
- EtherCAT/OD 변환·영구 저장은 Soft ESC, 운전 상태·움직임·장치 제한/Fault는 동작 모델이라는 경계와 기존 기능 모델 프로세스의 FMI 호출·장애 격리를 기록했다.
- RF-015 정책/시험 기준 선행 → 기존 동작 FMU 전환·비교 → FMU에서 동작 개선·통합 검증을 권장 순서로 연결했다. FMI 버전·구현 언어·변수 계약·기존 CSP/회전 보존은 미결정 사항이다.
- RF 목록과 프로젝트 계획 집계를 갱신했다. 문서만 변경했으며 코드·저장 파일·실행 중 세션은 변경하지 않았다.

## 2026-11-26 — RF-015 위치 제한 정책 합의

- 사용자 동의를 RF-015에 기록: PP 범위 밖 명령 거부·감속 정지, PV/Jog 제한 방향 차단·역방향 복귀, 경계값 허용, 잘못된 한계 거부.
- 한계에서 감속 중 초과 허용·위치 강제 고정 제외, Warning/제한 활성·Enable 유지, 차단 명령 자동 재실행 방지를 명시했다.
- 일반 Stop/Halt/Quick Stop/Disable은 별도 미결정 사항으로 유지한다. 문서만 변경했으며 모델/실행 세션은 변경하지 않았다.

## 2026-11-26 — RF-015 제목 정리 및 정지·재개 정책 합의

- RF-015 제목을 '축 동작 모델의 운전 정책 및 호환성 검증'으로 정리하고 RF 목록·README에 반영했다. 직선축 중심 구현·Copley 기존 범위 회귀·회전/CSP 확장 제외 경계는 유지한다.
- 사용자 동의한 Stop/Halt 감속·이동 취소, Quick Stop 옵션 2, Disable 즉시 정지 근사, 이전 이동 자동 재개 금지와 정지/목표 도달 구분을 기록했다.
- Homing·초기/원점 상태·파라미터 반영 정책은 다음 논의 대상이다. 문서만 변경했고 구현/실행 환경 변경은 없다.

## 2026-11-26 — RF-015 가상 Homing 정책 합의

- F-KR의 정지·Enable 상태에서 현재 좌표를 0으로 지정하는 가상 Homing, 시뮬레이션 시간 0.1초 완료와 중단·재시작·원점 상태 유지 조건을 기록했다.
- 좌표 변경과 실제 이동을 구분하고 한계값 자동 변경은 제외했다. 원점 전 PP 거부, PV/Jog 위치 제한 적용 및 Copley 기존 referenced 정책 유지에 합의했다.
- 운전 중 파라미터 반영 시점은 다음 논의 대상이다. 문서만 변경했고 구현·실행 환경은 변경하지 않았다.

## 2026-11-26 — RF-015 PP 실행 프로파일 고정 합의

- 새 PP 수락 시 목표·속도·가속·감속을 함께 실행 상태로 확보하고, 이동 중 OD 변경은 다음 PP부터 적용하는 F-KR 정책을 기록했다.
- 0x6081 변경을 현재 PP에 즉시 반영한다는 제안을 철회했다. 실제 CMMT 사양 검증과 구분하고 운전 제한·정지 설정 및 새 PP 요청 처리는 후속 논의로 남겼다.
- 문서만 변경했으며 구현·운전은 변경하지 않았다.

## 2026-11-26 — RF-015 이동 중 새 PP 요청 무시

- 사용자 결정에 따라 이동·감속 중 새 PP 요청은 오류/Fault 없이 무시하고 현재 동작을 유지한다.
- OD 설정값은 유지하되 대기열·자동 재실행은 없으며, 정지 후 새 시작 요청을 요구한다. 수락 신호와 Motion Server 대기는 구현 전 검증 대상으로 남겼다.
- 문서만 변경했으며 실행 환경·코드는 변경하지 않았다.

## 2026-11-26 — RF-015 정지 감속값 적용 합의

- PP는 시작 시 확보한 감속값, PV/Jog 정지는 요청/한계 검출 시점의 0x6084, Quick Stop은 요청 시점의 0x6085를 사용한다.
- 감속 시작 후 설정값 변경은 현재 정지에 반영하지 않는다. 새 Quick Stop과 Disable의 우선 처리는 유지한다.
- 문서만 변경했으며 코드·실행 환경 변경은 없다.

## 2026-11-26 — RF-015 PV/Jog 속도·방향 변경 합의

- 목표 속도/저속·고속 변경의 가감속 추종, 방향 반전 시 0을 거친 반대 방향 가속, Jog 양방향 동시 ON/모두 OFF 정지를 기록했다.
- 일반 운전 중 가감속 변경은 다음 주기 반영, Stop/Halt/한계 정지 중 감속값은 고정한다. 한계 차단 후 재개 조건을 우선한다.
- 공통 정책을 모델별 지원 모드에 적용하며 현재 Copley에 PV/Jog를 추가하는 요구가 아님을 명확히 했다.
- 문서만 변경했고 구현·실행 환경은 변경하지 않았다.

## 2026-11-26 — RF-015 위치 한계의 운전별 적용 합의

- 위치 한계는 PP 수락 또는 정지 후 새 PV/Jog 운전 시작 시 확보하며, 운전 중 OD 변경은 다음 운전에 적용한다.
- PV/Jog 방향·속도 변경은 동일 운전으로 취급한다. 잘못된 범위는 쓰기 단계에서 거부하고, 다음 운전 시 새 범위 밖 위치에서는 안쪽 복귀만 허용한다.
- 운전 중 새 범위를 즉시 적용하는 제안을 폐기했다. 문서만 변경했다.

## 2026-11-26 — RF-015 정지 중 모드 변경 합의

- 이동·감속 중 모드 변경 요청은 오류/Fault 없이 무시하고 현재 모드·동작을 유지한다.
- PDO 요청값이 정지 후에도 유지되면 적용하며, 0x6061은 실제 적용 모드를 표시한다. 별도 요청 대기열은 두지 않는다.
- 문서만 변경했으며 코드·실행 환경은 변경하지 않았다.

## 2026-11-26 — RF-015/022 단위 변환 책임 합의

- 기존 OD 원시값·단위 설정을 유지하고 어댑터가 변환하며 F-KR FMU는 물리 단위로 계산하도록 기록했다.
- 별도 counts_per_unit 설정이나 FMU의 OD 주소 직접 접근은 추가하지 않는다. 기존 단위 객체 접근 권한은 이 결정으로 변경하지 않는다.
- 문서만 변경했으며 구현은 미착수다.

## 2026-11-26 — RF-015 전체 리뷰·구현 대상 및 합격 기준 정리

- 날짜별 중복/상충 문구를 현행 정책으로 통합했다. 이동 중 목표 OD 변경/새 PP 요청과 현재 이동의 분리, 다음 운전 한계 적용, 모드 요청/적용 분리를 명확히 했다.
- Linux 모델/서버 및 Windows 서버 보조 대조, 메모리상 모델 7개 관찰, 기존 OD/어댑터/Fault/SDO 20개 회귀 통과. 새 정책 구현/물리 검증과 구분한 보고서를 Doc/Validation/RF-015에 작성했다.
- 사용자 최종 결정: 운전 중 PP의 B8 기반 차단은 Motion Server 별도 작업. 디바이스는 Fault 없는 방어적 무시를 유지하며 정상 순차 시험과 중복 명령 방어 시험을 분리한다.
- RF-015에 수정 묶음 A~F·검증 순서·합격 기준과 완료 점검을 정리했다. Quick Stop의 상태뿐 아니라 0x605A 정의·0x6085 공개/유효값 지원 부족도 기록했다.
- RF-014 및 Motion Server 코드는 변경하지 않았다. FMU 구현으로 작업을 전환하지 않았으며 실행 중 Docker/장치/저장 파일은 조작하지 않았다.

## 2026-11-26 — 서버 신규 운전 제한 호환성 검토

- 사용자 제공 PP/PV/Homing/모드 정지 중 제한, Stop/Disable 예외, Jog 운전만 예외(모드 전환은 정지 중)를 RF-015와 대조했다.
- API move_vel(0) 제한과 Stop 내부 PDO 속도0 명령을 구분했다. F-KR 정책과 호환되며 구현 후 검증이 필요하다.
- 실제 Copley FMU 오프라인 시험에서 운전 중 B8 OFF 및 Halt 이후 이동 지속을 확인하고 RF-015/검토 기록에 차이로 분리했다. Disable은 해당 시험에서 정지했다.
- 서버/모델 제품 코드·실행 중 컨테이너는 변경하지 않았다.

## 2026-11-26 — RF-015 구현 1~4단계

- 사용자 요청에 따라 추가 개입 없이 계약 시험, OD/실행 상태 분리, PP/PV/Jog/한계/모드, Stop/Halt/Quick Stop/Disable/Homing/Reset을 구현했다.
- 신규 정책 시험 34개 통과. 전체 단위 시험 123개 중 122개 통과·Windows PySOEM 전용 1개 건너뜀.
- NIC 없는 혼합 4축 매핑/저장 복원/PP 시험 및 IPC 장애 8개 사례 통과. 보고서: [구현·시험 결과](Validation/RF-015/implementation-20261126.md).
- Quick Stop OD를 공개했으나 영구 저장 키/스키마는 유지했다. 신규 Quick Stop 설정의 영구 저장 계약과 어댑터 단위 경계·Docker/물리 통합은 5단계에 남겼다.
- RF-014, Motion Server, 기존 state 및 실행 중 컨테이너는 변경하지 않았다. RF-015 전체 완료로 처리하지 않았다.

## 2026-11-26 — RF-015 5단계·새 이미지 적용·물리 통합

- 어댑터 소유 FKrUnits를 통해 직선축 동작 상태를 SI로 계산하도록 변경했다. OD 원시값/단일 OD/IPC/PDO 계약 유지.
- Quick Stop 0x605A/0x6085를 영구 저장에 포함: F-KR schema 3/23개, Copley schema 1 유지. 구형 시작 거부 및 기존 명시적 오프라인 이관 경로·백업·검증을 적용했다.
- 단위 128개 중 127개 통과·1개 건너뜀, Docker CTest 6개·IO FMU 12개·Copley FMU 8개 및 CPX/매핑/IPC 회귀 통과.
- F-KR 2축 기본 운전, 임시 F-KR 3축의 Quick Stop 포함 운전, 원래 F-KR/Copley 4축+실린더 6회 혼합 물리 시험 통과. 상태 표본 WKC 불일치 0.
- 실제 SDO Quick Stop 감속 2345/3456 저장·컨테이너 재생성 후 복원 확인, 원래 1000 복원·저장. 기존 21개 값과 Copley 파일 보존 확인.
- 원래 .env·모델 구성·Motion Server basic 모드 복원, 새 이미지 실행, WKC 24/24, 전체 Disable/정지·조작권 반환.
- [5단계 결과](Validation/RF-015/stage5-20261126.md). 세부 경계 전체의 물리 반복/장시간 RT 검증을 완료했다고 주장하지 않는다. Motion Server 소스·RF-014·Copley 지원 범위는 변경하지 않았다.

## 2026-11-26 — RF-022 제작 방식·OD 책임 경계 확정

- FMI 3.0 Co-Simulation, C++ 이식, 기존 Docker Builder의 Linux FMU 빌드를 합의했다. Python 모델은 RF-015 동작 전환 동등성 비교 기준으로 유지한다.
- OD 소유는 CiA402 Drive 공통 계층이며 어댑터는 기존 OD↔FMU 값 변환·결과 반영을 담당함을 재확인했다. 어댑터의 별도 OD 생성/소유로 해석하지 않는다.
- RF-022의 과거 선행 순서 문구를 현재 RF-015 구현 기준(88d7f40)에 맞게 정리했다. 입력/출력 계약은 제안·논의 단계이며 구현·Export·시험은 진행하지 않았다.

## 2026-11-26 — RF-022 FMU 입력·출력 계약 확정

- Controlword/Mode와 물리 단위 목표·프로파일·한계·완료 조건 입력, Statusword/적용 모드/현재 위치·속도 출력을 RF-022에 반영했다.
- PDO 매핑 여부와 무관하게 공통 OD를 읽고, 운전 중 입력 갱신의 실제 적용은 RF-015 정책을 FMU에서 유지한다.
- 별도 Stop/Reset/Homing 입력·dt 입력·Moving/Referenced 중복 출력은 만들지 않는다. 저장 경로/OD 주소/매핑을 FMU에 전달하지 않는다.
- 비활성화·재생성·Fault 및 회전 단위는 다음 논의 대상이다. 문서만 변경했으며 구현·컨테이너·장치 상태는 변경하지 않았다.

## 2026-11-26 — RF-022 실행 장애 복구의 현재·장기 범위

- FMI 호출 실패/비정상 출력 및 모델 Host 종료/timeout은 현재 수동 Docker 재시작으로 복구한다.
- 장기적으로 외부 요청을 통한 모델 재초기화를 지원하되, 해당 관리 인터페이스·실행부 복구는 이번 RF-022 범위에서 제외한다.
- FMU reset 입력 추가나 축 Fault Reset 의미 확대를 확정한 것은 아니다. 코드·실행 환경은 변경하지 않았다.

## 2026-11-26 — RF-022 직선·회전 FMU 2개 선택 확정

- 공통 C++ 코드로 직선용(m 계열)/회전용(rad 계열) FMU를 분리한다. 단일 FMU 초기 설정으로 차원을 전환하는 제안은 채택하지 않는다.
- 기존 DEVICE_SIMULATOR_AXIS_MODELS=f_kr_cmmt와 축별 AXIS_MODES=linear/rotary 조합으로 선택한다. 새 모델 식별자나 선택용 환경변수는 추가하지 않는다.
- 기존 OD 단위·저장소 연결을 유지하고 회전 단위 변환은 어댑터에서 처리한다. Copley 지원 범위는 변경하지 않는다.
- RF-022 입출력 표의 직선/회전 단위와 잔여 논의 문구를 정리했다. 문서만 변경했으며 코드·.env·저장 파일·컨테이너는 변경하지 않았다.

## 2026-11-26 — RF-022 합의 통합·구현 계획

- 기존 dt를 FMI doStep에 그대로 전달하고 같은 입력/시간 시퀀스로 Python 기준 모델과 비교한다. 논리 상태는 일치, 위치/속도 수치는 기존 OD 해상도를 기준으로 검증하며 별도 사용자 선택 사항으로 늘리지 않는다.
- 기존 비활성화·재생성·Fault/Reset 정책과 현재 Docker 재시작/장기 관리 인터페이스 범위를 RF-022에 통합했다.
- 기준 시험 → C++ 코어/직선·회전 FMU → 어댑터 → Docker/자동 회귀 → 물리 통합의 5단계 계획과 산출물·검증 기준을 기록했다.
- 구현/Export/배포는 시작하지 않았다. 문서만 변경했다.

## 2026-11-26 — RF-022 1~4단계 구현·자동 검증

- 사용자 승인에 따라 Linux 작업 공간에서 기준 모델 확보 → C++ 코어/FMU 2개 → 어댑터 → Docker 회귀까지 진행했다.
- FMI 3.0 CS 직선(m 계열)/회전(rad 계열) native FMU 생성. 기존 f_kr_cmmt + AXIS_MODES 선택, 저장 schema 3/23개 파라미터·축 ID·OD/매핑/IPC 계약 유지. Python fallback 없음.
- Python 기준을 tests/reference에 보존. 기존 RF-015 파일과 바이트 일치를 확인했다. FMU에는 OD 주소·저장소·매핑을 넘기지 않는다.
- 정상 입력의 6,446 tick 비교: Statusword/Mode 불일치 0, 인코딩된 위치·속도 차이 0. 회전 부동소수점 차이는 고정 허용값 1 raw LSB 이내. 200° 누적 회전·Homing 완료/취소/재Homing·정지/한계/Reset 경계를 포함했다.
- 단위 128개 중 127개 통과/1개 건너뜀, CTest 6개, 실제 F-KR FMU 12개·IO 12개·Copley 8개 및 매핑/저장/IPC 장애 8개 시나리오 통과. 최종 Runtime 이미지에서도 최신 F-KR 12개 재검증.
- FMU 호스트 반복 빌드 해시 일치, Docker native 산출물·provenance 및 컴파일러 없는 Runtime 확인. 잘못된 물리 입력은 FMI 오류로 거부한다.
- 신규 이미지 빌드 완료. 기존 운영 컨테이너는 이전 이미지 running/healthy 유지. .env·state·실제 장비는 수정하지 않았다. 5단계 물리 적용/통합은 남아 있다.
- [검증 보고서](Validation/RF-022/stage1-4-20261126.md). 이번 요청에 커밋/푸시는 포함되지 않아 수행하지 않았다.

## 2026-11-26 — RF-022 5단계 물리 통합 완료

- 새 FMU 이미지 적용 후 기존 F-KR 2축 기본 운전 192개 표본, F-KR/Copley/실린더 동시 왕복 6회·235개 표본, 임시 F-KR 직선 2축/회전 2축 운전 410개 표본에서 WKC 불일치 0.
- 실제 SDO 0x6085 raw 2345/3456 저장·컨테이너 재생성 후 복원 확인. 이후 원본 파라미터 파일 복원 및 바이트 동일 확인.
- Model Host SIGSTOP 전환·장애 457개 표본 WKC 24/24, 가상축 Fault·Slave 생존, Host 의존 SDO Abort, 축 Reset/SIGCONT로 자동 복귀하지 않음 확인. Docker 재시작·Master 초기화 후 F-KR 두 축 새 Homing/PP 3→0 mm 통과.
- 원래 .env·Master basic 모드·혼합 구성 복원, 새 이미지 healthy. 파라미터 4개 원본 동일, PDO 매핑 내용/identity 동일(재연결 revision 24→26). 전체 정지/Disable·Fault 없음·조작권 반환·가상 IO 출력 복원.
- FMI 호출을 포함한 F-KR adapter 계산 평균은 약 0.015→0.113 ms 증가. PDO frame 평균은 약 0.088→0.089 ms로 관측됐다. RT 향상/전수 프레임 보증으로 해석하지 않는다.
- [RF-022 5단계 결과](Validation/RF-022/stage5-20261126.md)와 요약 작성, RF-022 완료 처리. 이번 요청에는 커밋/푸시가 없어 수행하지 않았다.

## 2026-11-26 — RF-015 완료 판정 및 DT Demo 잔여 우선순위

- 사용자 동의로 RF-015를 완료 처리했다. 세부 한계/중복 명령/Fault 중 취소는 기존 자동 시험·RF-022 코어/실제 FMU 회귀 근거로 인정하며 추가 물리 반복은 요구하지 않는다. Copley B8/Halt 차이와 확대 운전 기능은 범위 밖으로 유지한다.
- RF 목록을 제품 19개 중 완료 15/진행 중 1/예정 3으로 갱신했다. 프로젝트 계획/Demo 분석/README의 오래된 IO 미구현·축 시험 미완료 표현을 현행 근거와 일치시켰다. 과거 검증 기록은 당시 범위를 유지한다.
- 다음 우선순위는 RF-012 최종 3직선축+CPX/Loader 배포 구성 → 새 Linux Edge #2 실제 배포/재부팅 복원 확인이다. RF-021은 정격 유량 조정 필요 시, RF-019/020은 장기 후속이다. 외부 DT 라우팅·Pairing·정렬·ROS2/Omniverse는 Soft ESC 구현 범위에 넣지 않는다.
- RF-022 소스·어댑터·Docker·자동 시험·물리 검증 기록과 함께 커밋/푸시하도록 요청받았다. 이번 마무리에서는 운영 컨테이너·Motion Server·.env·state를 변경하지 않는다.

## 2026-11-26 — RF-012 잔여 작업 보류 및 커밋 전 확인

- 사용자 결정: Demo용 3직선축·CPX/Loader 설정 확정과 새 Edge PC 배포 검증은 나중에 Demo 사양 장비 설정 시 함께 진행한다. RF-012를 보류로 변경하고 다음 작업 우선순위에서 제외했다. 제품 RF 상태는 완료 15/진행 중 0/보류 1/예정 3이다.
- 다음 기능 후보는 선택적 RF-021, RF-019/020은 장기 후속으로 정리했다. 새로운 구현 착수는 하지 않았다.
- Git에 올릴 파일만 별도 폴더로 복사해 누락된 파일 의존이 없는지 확인했다. 기존 검증 FMU를 사용해 단위 128개(127 통과/Windows 전용 1 제외), 실제 F-KR FMU 12개·6,446 tick 비교가 통과했고 변경 문서의 상대 링크도 정상이다. 운영 세션과 장비는 조작하지 않았다.
- Linux의 GitHub DNS 해석 실패로 직접 push할 수 없어, Linux 커밋을 Git bundle로 Windows에 전달해 동일 main 커밋을 일반 push하는 경로를 사용한다. unrelated untracked 파일 3개는 포함하지 않는다.

## 2026-11-26 — Soft ESC v1.0 릴리즈·신규 RF 구현 동결

- 사용자 요청으로 현재 구현·검증 상태를 v1.0.0 릴리즈 기준으로 확정했다. Python 프로젝트 버전을 1.0.0으로 맞추고 릴리즈 기록·ADR-011을 추가했다.
- DT Demo 완료 전에는 버그와 기구현 기능의 미비점을 TD로만 보완한다. RF-021은 Demo 이후, RF-019/020은 v1.0/Demo 범위 외 장기 구상, RF-012 최종 설정·새 PC 배포는 Demo 장비 설정 때 수행한다. 제품 RF는 완료 15/보류 4다.
- README를 최신 Windows Motion Server README의 기능 소개/플랫폼/시작/운영/문서/폴더 안내 흐름에 맞춰 영문으로 재작성했다. Linux Motion Server README는 과거 구조여서 최신 Windows 문서를 기준으로 했다.
- v1.0 런타임은 물리 검증한 RF-022 이미지와 동일하다. 버전 고정 태그 및 로컬 오프라인 배포 묶음, 공개 GitHub 소스 릴리즈와 F-KR FMU/체크섬 산출물을 준비한다. 기존 운영 컨테이너·설정·state는 변경하지 않는다.

## 2026-11-27 — v1.0 실린더 FMU 다운로드 추가

- 사용자 요청으로 기존 v1.0 Docker에 포함된 실린더 FMU를 GitHub 릴리즈의 개별 다운로드 자산으로 추가한다. model_artifacts 전체 Git 등록 요청은 취소 상태를 유지한다.
- 기존 검증 SHA-256 `34b14a7967042fe3abaabab4de6086e8a29324faeb3a2ab29f569c590e2cac42` 및 ZIP CRC를 확인했다. 바이너리 수정·재빌드·재배포 없이 원본 파일을 사용한다.
- 원본 모델 MIT 라이선스/고정 출처 안내, 별도 cylinder-manifest.json/SHA256SUMS-cylinder를 제공한다. 기존 태그·이미지·F-KR 자산·기존 체크섬은 유지한다.
- README와 릴리즈 문서에 다운로드 경로·보충 자산·Linux 검증 범위를 반영했다. 신규 RF 기능 구현이 아니다.

## 2026-11-30 — RF-023 로그 개선 완료

- 사용자 합의 3개 독립 카테고리 System / Device / Debug 구현. RF 등록·구현 명시 요청을 유지보수 방침의 예외로 기록.
- 기본 전체 OD/PDO JSON 덤프 제거, UTC/run ID/발생 프로세스/세부 종류 통일.
- 축·IO 주기 스냅샷, SDO 요청/응답/Abort, EtherCAT 전환/매핑·영구 저장/진단 출력 분류.
- 새 .env 스위치/주기와 legacy CYCLE_STATS_LOGS fallback; 기존 Fault/SDO/저장 계약 유지.
- Docker 전체 회귀 및 실제 System/Device/Debug ON, 전체 OFF, 최종 System-only 운영 확인.
- Motion Server 재기동·초기화 복원, 4 Slave OP/WKC 12/12, 축 3개 정지. 이동 명령 없음.
- 운영 Loader 임시 설정을 .env에 보존. :dev 이미지 적용, v1.0 릴리즈 태그/이미지/FMU 유지.
- 상세: [RF-023 검증](Validation/RF-023/validation-20261130.md).

## 2026-12-01 — TD-002 장시간 IO/FMU 시간 오차 원인 조사 및 등록

- 사용자 보고: 두 Loader에서 `IO scheduler and FMU time differ` 발생 후 계산 정지, HMI에는 마지막 Unload 센서 상태가 정상처럼 유지됨.
- main `17d6d4dfb00e6b1724496d30bbd4ea4cc00fc0c2`의 IO runtime·FMI IO 어댑터·공통 실행기를 대조했다. `steps * .008`과 반복 `time += .008`의 반올림 경로 차이로 현재 isclose 허용치를 초과한다.
- IEEE 754 binary64 수치 재현에서 4,422,677회 성공 후 다음 검사(모델 시간 35381.416s, 9시간 49분 41.416초)가 최초 실패했다. 오차 3.538145392667502e-6s, 허용치 3.5381416003538143e-6s. 실제 FMU/물리 장시간 시험 결과가 아니다.
- 모델 fault 래치와 마지막 정상 IO 계속 전달 경로를 확인했다. 내부 로그는 `feedback_valid=false`/`restart_required=true`지만 모델별 상태를 IO PDO에 전달하지 않는 것은 기존 RF-013 경계다. HMI 구현과 운영 원본 로그/배포 버전은 직접 검증하지 않았다.
- [TD-002](TD/TD-002-io-fmu-time-drift.md)에 재현 코드·기존 계약·복구·수정 영향·완료 기준을 등록하고 TD 목록을 갱신했다. 공통 시간 기준 통일과 IO/F-KR/Copley 회귀를 후속 수정 범위로 기록했다.
- 상태: 원인 확인·수치 재현·문서 등록 완료, 제품 수정 미착수. 운영 컨테이너·장비·설정·state는 변경하지 않았다.

## 2026-12-01 — TD-002 IO/FMU 시간 누적 오차 수정 및 검증

- IO 실행기에 고정 스텝 옵션을 추가하고 정수 스텝 경계에서 현재/다음 시각을 환산하도록 수정했다. 시간 불일치 검사는 유지한다.
- 8ms 계산·일시정지 시 시간 유지·따라잡기 없음·모델별 독립성·Fault/timeout·마지막 정상 IO 유지 정책 및 F-KR/Copley의 가변 dt 경로를 보존했다.
- 결정적 450만 스텝과 실제 실린더/아날로그 FMU 각각 모델 시간 10시간을 통과했다. 기존 4,422,677스텝 실패 경계 전후를 포함한 네이티브 시간 표본 오차 0초.
- 단위 143개 중 142 통과/Windows 전용 1 제외, 실제 FMU IO 13·F-KR 12·Copley 8개 통과. 계산/출력 읽기 오류 주입 후 시간·출력·Fault 및 독립 모델 유지 확인.
- 새 dev 이미지의 Docker 전체 빌드·통합 시험과 패키징 소스 해시 확인 완료. 기존 운영 컨테이너·Motion Server·설정·state는 변경하지 않았다.
- [TD-002 검증 기록](Validation/TD-002/validation-20261201.md)과 TD 상태를 갱신했다. 커밋/푸시·운영 적용은 대기 상태이며 기존 RF-023 작업 변경도 보존했다.

## 2026-12-01 — TD-002 운영 이미지 적용 및 완료

- 사용자가 기존 Simulator 컨테이너를 정지한 뒤 새 dev 이미지(e9865b75c878)를 공식 start.sh로 적용했다. 설정·장치 파라미터 저장소는 유지했다.
- Motion Server 버스 재연결 완료. 명령 처리 중 참조 클라이언트 heartbeat가 한 차례 만료됐지만 새 접속으로 initialized/normal, 4 Slave OP와 WKC 12/12를 확인했다.
- Loader 2개의 독립/동시 방향 DO 4패턴 × 2회, 총 8건의 DI 끝단 응답을 확인했다. DO 원상 복원 및 제어권 반납. 축 이동 명령 없이 3축 속도 0 확인.
- 정상 진단·연속 WKC 12/12·Simulator 오류 로그 0건 확인 후 TD-002를 완료 처리했다.
- [운영 검증](Validation/TD-002/validation-20261201.md). 기존 RF-023과 TD-002를 구분해 커밋/푸시하며 임시 파일은 제외한다. 새 릴리즈 태그는 생성하지 않는다.

## 2026-12-01 — 재연결 후 축 준비 책임 및 검증 범위 명확화

- 사용자 결정: Soft ESC의 현재 CiA402 상태 전이는 유지하고 Motion Server 측 수정은 별도 진행한다.
- F-KR 모델 재생성은 0x0040에서 시작한다. OP만으로 자동 준비하지 않는다. Motion Server가 최초 기동·재연결 시 필요한 0x0006 → 0x0007과 0x0023 확인을 수행하고, 마지막 0x000F/Enable은 사용자 요청으로 처리한다.
- ADR-008과 RF-022에 책임 구분을 반영했다. Motion Server 구현·배포 완료를 의미하지 않는다.
- TD-002 운영 결과의 정상 범위를 OP/WKC·Loader IO·축 정지/Fault 없음으로 한정했다. 기록된 3축 SW는 0x0040이며 Servo On·Operation Enabled 확인은 누락됐음을 검증 문서와 결과 JSON에 명시했다.
- Soft ESC 코드·설정·실행 세션 변경 없이 문서만 수정했다. TD-002 시간 오차 수정 완료 상태는 유지한다.

## 2026-12-01 — TD-003 F-KR 명시적 Fault Reset 계약 보완

- TD-003 등록. native 및 남아 있는 Python F-KR 상태 머신의 공통 Disable Voltage 처리가 Fault를 해제하던 분기를 수정했다. Fault는 bit7 Reset 요청 전까지 유지한다.
- 정상 상태·Reset 이후 0x0006 → 0x0007 → 명시적 Enable 전이, 위치/완료 원점 보존·Homing 취소, 실행부의 Reset 에지/원인 검증과 재시작 요구를 유지했다.
- native 직선·회전 각 65,536명령, Python Fault 65,536 및 비-Fault 327,680 조합 통과. 수정 전 새 회귀 실패도 확인.
- FMU 2개 재빌드·metadata/provenance 검증, Docker CTest 7개·단위 148개(Windows 전용 1 제외)·실제 F-KR 12/IO 13/Copley 8 및 통합 회귀 통과.
- 사용자 요청으로 새 dev 이미지(21ece2e36d4a) 운영 기동. health/4 Slave/NIC/저장값 복원 및 실행 FMU 해시 확인. 로컬 model_artifacts도 갱신하고 이전 산출물을 build/td003/before-fmus에 보관했다.
- Motion Server 빌드·재기동은 사용자가 별도 진행 중이며 연동 시험은 나중에 하기로 결정했다. OP/WKC·Servo On·물리 Fault/Reset은 확인하지 않았다.
- [TD-003 검증 기록](Validation/TD-003/validation-20261201.md). 이전 상태 전이 책임 관련 문서 변경과 임시 파일은 보존했으며 커밋/푸시는 수행하지 않았다.

## 2026-12-01 — TD-004 설정 오류와 독립적인 Docker 종료

- 사용자 요청대로 TD-004 등록 후 stop.sh를 수정했다. 시작용 common.sh 및 .env 검증을 종료 경로에서 제거했다.
- 저장소 working_dir·simulator 서비스·일반 서비스 Compose 라벨로 기존 대상을 조회한다. 15초 정지 후 컨테이너만 제거하고 볼륨/파라미터는 보존한다. 복수 대상 및 Docker 실패를 성공으로 숨기지 않는다.
- Docker 스크립트 시험 14개 및 실제 Exited 컨테이너 정리/반복 종료, 격리된 running 컨테이너 종료 시험 통과.
- 사용자 .env 해시와 state 11개 파일 메타데이터, 기존 Motion Server ID/실행 상태 유지 확인. 실제 binding 설정은 변경하지 않았다.
- [TD-004](TD/TD-004-stop-with-invalid-environment.md)를 완료 처리하고 README에 종료·수정·재기동 절차와 종료 시 설정 미검증 원칙을 기록했다. 이미지 재빌드·재기동·커밋/푸시는 수행하지 않았다.

## 2026-12-01 — TD-005 사용자 오류 출력 개선 등록

- 사용자 요청으로 start.sh 설정 실패 시 내부 파일 경로·코드 행·Traceback이 그대로 표시되는 문제를 TD-005로 등록했다.
- 기본 출력은 문제 설정 항목·원인·수정 안내 중심으로 하고, 상세 traceback은 기존 Debug 경로로 제공하는 방향 및 완료 기준을 기록했다.
- 신호명 오타와 방향/자료형 불일치의 구분, 잘못된 로그 설정에서도 오류 보고 가능, 실패 종료 코드 및 기동 차단 유지가 검증 대상이다.
- [TD-005](TD/TD-005-user-facing-error-output.md) 상태는 등록/미착수다. 구현·설정 변경·컨테이너 조작은 수행하지 않았다.

## 2026-12-02 — TD-006 Jog Low·High 속도 OD 보완 등록

- [TD-006](TD/TD-006-jog-speed-od.md)에 ESI 정의와 SDO 공개·FMU 속도 입력·저장 연결의 누락을 기록했다.
- 사용자 결정: 직선축 초기값은 Low 10 mm/s·High 20 mm/s. 변경값은 다음 Jog 시작부터 적용하며 현재 운전 설정은 유지한다.
- OD 물리 단위 변환·회전축 초기값·two_phase 선택 및 저장 스키마 호환성을 구현 전 확인 대상으로 구분했다.
- 상태는 등록/미착수이며 코드·설정·저장값·실행 세션 변경, 커밋·푸시는 수행하지 않았다.

## 2026-12-02 — TD-006 Jog 속도 OD 구현 및 TD-002/003 완료 평가

- 회전축 Low/High 초기값을 10/20 deg/s로 확정했다. 직선 10/20 mm/s와 함께 F-KR SDO 0x2186:02/05·어댑터·FMI 입력·native/Python 동작 모델·저장으로 연결했다.
- 현재 Jog의 속도 쌍은 시작 시 고정하고 SDO 변경은 다음 Jog 시작에 적용한다. 기존 운전/정지/Fault 정책과 Copley 범위는 유지했다.
- F-KR 저장 schema 4, 구형 파일은 기동 시 거부한다. 기존 명시적 오프라인 이관 도구를 확장해 원본 백업과 기존 설정 보존을 검증했다. 운영 state는 이관하지 않았다.
- CTest 7, 단위 154(153 통과/Windows 전용 1 제외), 실제 F-KR 12+Jog 10·IO 13·Copley 8 통과. 직선/회전 CoE 메일박스 SDO/Abort, 별도 컨테이너 간 저장·복원, 4축 혼합/동적 매핑 회귀 통과.
- 새 이미지 ethercat-device-simulator:td006과 FMU/provenance 준비 및 해시 검증 완료. 기존 운영 컨테이너·:dev·.env·state·Motion Server는 유지했다. TD-006 운영 적용/새 기능 수동 확인은 대기다.
- TD-002는 기존 장시간/운영 검증 근거를 재평가하여 완료 유지. TD-003은 사용자 확인(Motion Server 연동 하루 이상 운전, Fault Reset 구현 정상, 전날 상태 미전이는 드라이브 설정 원인)을 반영해 완료 처리했다. 사용자 수동 결과와 자동 계측 근거를 구분했다.
- [TD-006 검증](Validation/TD-006/validation-20261202.md). 커밋·푸시는 이번 요청에 포함되지 않아 수행하지 않았다.

## 2026-12-02 — TD-006 새 이미지 운영 적용

- 사용자 정지 및 새 이미지 기동 요청에 따라 전체 state 백업·이전 이미지 보존 후 복사본 사전 검증·운영 3축 명시적 schema 4 이관을 수행했다.
- 기존 파라미터와 PDO 매핑을 보존하고 Jog Low/High 10/20 mm/s 두 항목만 추가했다. .env는 변경하지 않았다.
- :td006 → :dev 적용 및 공식 start.sh 기동 완료. running/healthy, 4 Slave·enp1s0 준비, 저장값 복원·FMU 해시·Jog OD 공개 확인. 기동 오류 없음. OP/WKC·Master의 새 Jog 기능 검증은 아직 수행하지 않았다.
- [운영 적용 결과](Validation/TD-006/deployment-20261202.json). 커밋·푸시는 수행하지 않았다.


## 2026-12-07 — TD-007 CMMT 저장 메서드 상태 전이 수정

- 사용자 보고 Control/Status/Selection/Result=1/0/1/0/1을 근거로 조사하여 장치 저장 코드와 F-KR 주기 처리의 Status=0 자동 기록 및 중복 Start 재저장을 확인했다.
- [TD-007](TD/TD-007-parameter-save-method-lifecycle.md)에 계약을 등록하고, Ready → Executing → Ended/Error 유지 → 명시적 reset의 장치 메서드를 구현했다. 실행 중 reset은 0x08000000 Abort, 중복 Start는 재실행하지 않는다.
- OD 사본 생성은 모델 요청 스레드, 실제 파일 IO는 worker로 분리했다. 파일 완료 뒤 단일 OD 결과를 게시하며 파일 실패는 모델/Slave 종료나 운전 Fault로 전환하지 않는다.
- CTest 7, Python 204 중 203 통과/Windows 전용 1 제외 및 F-KR·Copley CoE 저장/Abort·CPX·동적 PDO·혼합 4축 회귀 통과. [검증 기록](Validation/TD-007/validation-20261207.md).
- 사용자 준비 완료 후 state 백업·기존 이미지 보존, 새 이미지 운영 적용 healthy. .env·기존 3축 파일 보존. 실제 Motion Server API 검증은 버스 재연결의 실제 축 0 파라미터 재조회 실패로 진입 전 대기이며 별도로 기록했다.


## 2026-12-08 — Docker Compose 파일 배치 정리

- Motion Server의 docker/motion_server/compose.yaml 배치를 참고하여 Soft ESC 기본/외부 FMU Compose를 docker/compose.yaml 및 docker/compose.external-fmu.yaml로 이동했다. 기존 Dockerfile과 같은 디렉터리이며 scripts/docker 진입점은 유지한다.
- common.sh 경로, 오프라인 묶음 포함 경로, 기존 스크립트 시험, README/배포 안내/프로젝트 구조 문서를 갱신했다. 저장소 루트 --project-directory를 유지하여 .env·state·외부 FMU·build context·Compose project/working_dir 라벨 기준이 바뀌지 않는다. stop.sh의 설정 미검증/기존 라벨 탐색도 유지한다.
- 실제 Docker Compose 해석 결과가 이동 전후 동일함을 비교했다. 외부 FMU override의 상대 경로가 저장소 루트 기준으로 해석됨을 확인했다. 쉘 문법 검사, 관련 단위 시험 22개 및 다른 작업 디렉터리에서 status.sh 조회 통과.
- 기존 컨테이너 ID·StartedAt 및 .env 해시 유지. 이미지 재빌드·운영 재시작·데이터 변경·커밋/푸시는 하지 않았다. 근거: build/compose-layout-20261208 (ignored).


## 2026-12-08 — TD-007 수동 검증 확인 및 완료

- 사용자가 남은 실제 저장 검증 완료를 확인하여 TD-007을 완료 처리했다. TD 목록·본문·검증 기록·정량 요약을 함께 갱신했다.
- 실제 API 결과는 사용자 수동 확인이며 원본 로그/축별 횟수는 별도 수집하지 않았다. 2026-12-07 자동 시험과 재연결 실패 이력은 그대로 보존했다.


## 2026-12-10 — RF-024 직선 가상축 속도 분해능 개선 등록

- Linux 소스 및 운영 3개 F-KR 직선축 저장 파일에서 0x2194:02=3을 확인했다. 정수 속도 OD는 1 count=1 mm/s이며 위치는 0.001 mm/count다. Float32 Jog 설정과 회전축의 기존 0.001 deg/s 분해능은 별도로 구분했다.
- 사용자 요청에 따라 [RF-024](RF/RF-024-axis-velocity-resolution.md)를 보류/미착수로 등록했다. 목표는 직선 속도 지령·피드백의 0.01 mm/s 지원이며 단위 스케일, 관련 기본값·제한값·저장 호환성·Motion Server 변환 검증을 포함한다.
- TD-008의 Float32 정수 경계 오차 보정과 기능 범위를 분리했다. 기존 미커밋 코드·시험·TD 문서는 변경하지 않았다. 구현·실축/가상축 운전·설정/저장 파일 수정·이미지 교체·커밋/푸시는 수행하지 않았다.

## 2026-12-11 — RF-025 전용 NIC 제약 제거 장기 과제 등록

- 사용자 지정 이름으로 [RF-025](RF/RF-025-remove-dedicated-nic-requirement.md)를 보류/미착수 등록했다. 한 Edge 장치에서 Motion Server와 Soft ESC를 구동하며 실제·가상 장비를 동일 EtherCAT 버스로 사용하는 목표를 기록했다.
- 가상 네트워크·중계기·Master 통신 계층 확장 등 구현 방식은 채택하지 않았다. DC 타이밍 영향과 상세 범위·완료 기준을 포함한 구체적인 내용은 추후 결정한다.
- RF 목록을 갱신했으며 코드·운영 환경 변경, 커밋·푸시는 수행하지 않았다.

## 2026-12-16 — Motion Server TD-058 연동 시험 및 원복 완료

- [SDO 응답 지연·누락 요구사항 및 검토](Validation/Motion-Server-TD-058/README.md)를 보관했다. F-KR 가상축의 대상 OD와 성공 응답 분기 위치, 메일박스 처리 슬롯, 재전송 관측 및 복구 경계를 확인했다.
- Motion Server TD-058용 임시 이미지와 원복 도구를 Linux build/td058에 분리했다. PySOEM과 가상축 2개의 격리 시험 665주기 동안 WKC 불일치가 없었다. 격리 시험 후 사용자가 혼합 버스 시험을 완료했다.
- Motion Server 기록에서 6개 조건별 10,000주기, WKC 불일치 0건을 확인했다. 쓰기 ACK 누락 시 OD는 1회 변경됐다. 기존 운영 이미지·저장소 복귀와 가상축 OD 원래 값, WKC 24/24를 확인했다.

## 2026-12-18 — M3 외부 동작 모델 실행 구조 합의

- `main`의 `4ffccfe`에서 `feature/m3-external-model-runtime` 브랜치를 만들었다. [ADR-012](Design/ADR-012-external-model-interface.md)에 프로파일별 공통 어댑터와 모델별 Wrapper의 책임을 기록했다.
- Sync는 실제·가상 병렬 지령을 유지한다. Time Gear 설정 주체와 전달·확인 경로는 추후 검토한다. 모델 실행에 DT Only / Sync를 전달하지 않는다.
- [프로젝트 계획](project-plan.md)에 단일 축 PP를 기준으로 공통 모델 계약의 필수·선택 기능을 정하는 논의안을 추가했다. 코드·운영 환경·기존 RF 완료 판정은 변경하지 않았다.

## 2026-12-18 — M3 CiA 402 Drive 공통 입출력 합의

- [ADR-013](Design/ADR-013-drive-model-interface.md)에 PP·PV·Jog·가상 Homing 필수 지원과 입력 17개·출력 4개를 기록했다. Controlword와 Statusword는 UInt16으로 전달하며 동작 모델이 해석·생성한다.
- Quick Stop 방식과 소프트웨어 위치 상·하한의 입력명 변경을 반영했다. 직선축·회전축 FMU 재빌드와 외부 연동 검증은 M3 구현 시 진행한다. 이번 변경은 문서에 한정한다.

## 2026-12-18 — M3 Drive 제어·상태 워드와 상태 전이 합의

- [ADR-013](Design/ADR-013-drive-model-interface.md)에 F-KR CMMT의 CW·SW 비트 정의와 상태 판정, Enable·Disable·Quick Stop·Fault Reset, 모드별 수락·정지·재개 정책을 공통 규격으로 반영했다.
- 기존 F-KR C++ 코어 시험과 Python 회귀 시험 26개(Fault 유지, 직선축·회전축 FMU 동작 비교, Jog 속도)가 통과했다. 현행 로컬 실행 기준이며 M3 외부 연동은 미검증이다. 코드와 FMU는 변경하지 않았다.
- 추가로 코어에서 상태 6개와 16비트 Controlword 전체 조합(393,216건)의 한 Step 후 기본 상태를 전이표와 대조했다. 초기 속도 0.1 m/s, 모드 0, Step 8 ms 조건에서 모두 일치했다.

## 2026-12-18 — M3 Drive 주기 데이터의 비동기 교환 합의

- [ADR-012](Design/ADR-012-external-model-interface.md), [ADR-013](Design/ADR-013-drive-model-interface.md), [프로젝트 계획](project-plan.md)에 축별 최신 입력·출력 버퍼, N+1부터 결과 반영, 응답 지연 시 직전 상태 유지와 장기 미수신 감시 원칙을 기록했다.
- 명령 수락·완료 판정은 동작 모델이 수행한다. Soft ESC 측 명령 큐와 이력 재생은 두지 않는다. 이 시점에는 전송 방식을 보류했다. 코드·FMU·운영 환경은 변경하지 않았다.

## 2026-12-18 — M3 모델 주기 데이터 전송 합의 및 Time Gear 기록 정정

- [ADR-012](Design/ADR-012-external-model-interface.md)에 UDP Unicast, 고정 구조 바이너리, 양방향 독립 비동기 송수신, 주기 데이터 재전송 제외, Session ID·Sequence Number 사용을 기록했다. 당시에는 패킷당 축 수와 상세 배치를 보류했다.
- 기존 기록에서 Orchestrator와 Omniverse 간 Time Gear 직접 설정을 확정한 표현을 정정했다. 설정 주체, 전달 경로와 적용 확인 방법은 추후 검토한다.

## 2026-12-18 — M3 전체 가상장치 Process Image 일괄 전송 합의

- [ADR-012](Design/ADR-012-external-model-interface.md)에 방안 B를 채택했다. 모든 가상 Drive와 Remote I/O가 방향별로 한 이미지와 공통 헤더를 공유한다. 같은 EtherCAT 주기의 입력과 같은 Simulation Step의 출력을 각각 일괄 교환한다.
- 기본은 이미지당 UDP 데이터그램 하나다. 크기 초과로 분할하더라도 수신 측은 완전한 이미지만 적용하고, 일부가 누락되면 직전 유효 이미지를 유지한다.
- [ADR-013](Design/ADR-013-drive-model-interface.md)과 [프로젝트 계획](project-plan.md)을 갱신했다. 축당 17개 입력·4개 출력은 유지한다. 상세 패킷 형식, 모델 계산 장애 격리와 Time Gear 설정은 미정이다.

## 2026-12-18 — M3 Process Image 구성 단위 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 동작 모델 인스턴스별 표준 신호를 일괄 교환하는 원칙을 반영했다. Soft ESC가 EtherCAT 장치 구성과 채널 바인딩을 관리한다. 여러 station에 연결된 실린더도 이미지에 한 번만 포함한다.

## 2026-12-18 — M3 사전 정의한 인스턴스 이름으로 연결

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 이름 기반 매핑을 반영했다. Soft ESC는 매 주기마다 각 인스턴스 이름과 표준 입력 데이터를 함께 전송한다. 숫자 Model ID 협상은 두지 않는다.
- 이 단계에서는 이름 필드의 바이너리 표현과 Omniverse 응답 형식을 보류했다. 이번 변경은 문서에 한정한다.

## 2026-12-18 — M3 가변 길이 인스턴스 이름과 세션 내 고정 순서

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 양방향 인스턴스 블록을 정의했다. 이름은 길이 1바이트와 실제 ASCII 이름 1~64바이트로 표현하며, 종료 문자와 패딩은 넣지 않는다. 인터페이스 종류와 데이터 길이를 유지한다.
- 세션 동안 인스턴스 순서를 고정해 송수신 버퍼와 방향별 데이터 오프셋을 재사용한다. 새 세션에서는 배치를 다시 확인한다. 이 단계에서는 공통 헤더의 상세 형식을 보류했다.

## 2026-12-18 — M3 공통 헤더 24바이트 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)에 공통 헤더의 6개 필드와 오프셋, 초기 버전 및 입출력 메시지 종류를 기록하고 [프로젝트 계획](project-plan.md)을 갱신했다.
- Soft ESC가 생성한 Session ID를 Omniverse가 출력에 그대로 포함한다. 송신 순번은 양방향이 독립적으로 관리한다. Timestamp를 제외하고 새 유효 이미지의 로컬 수신 시각을 Watchdog 기준으로 사용한다.

## 2026-12-18 — M3 바이너리 표현과 Interface Type 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)에 Little Endian, 2의 보수, IEEE 754 binary64, UInt8 Boolean, ASCII와 패딩 없는 배치를 기록했다.
- 모델 입출력 계약별로 CiA 402 Drive `0x0001`, Double Acting Cylinder `0x0101`, Analog Delay `0x0201`을 할당했다. [ADR-013](Design/ADR-013-drive-model-interface.md)과 [프로젝트 계획](project-plan.md)에도 반영했다. 이 단계에서는 세션 초기화·재연결 정책을 보류했다.

## 2026-12-18 — M3 세션 메시지와 초기화·재연결 정책 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 `SESSION_REQ`(0x0010), `SESSION_ESTABLISHED`(0x0011), `SESSION_REJECTED`(0x0012)를 기록했다. 수립 성공 시 Soft ESC는 `READY`로 전환하고 첫 유효 모델 출력을 확인한 뒤 `ACTIVE`로 전환한다.
- 통신 재연결과 모델 재생성을 분리한다. 기존 세션 만료 후 새 ID로 통신을 복구하며 장애 이전 운전을 자동 재개하지 않는다. 이 단계에서는 메시지별 페이로드와 시간 기준을 보류했다.

## 2026-12-18 — M3 세션 메시지 페이로드와 요청 대상 일치 범위 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)에 요청 설명 필드, 헤더만 반환하는 성공 응답, 거부 사유 7종 및 이름 필드를 명시했다. DT Demo 예시의 세션 수립 요청은 115바이트, 성공 응답은 24바이트다.
- [프로젝트 계획](project-plan.md)에 요청 목록 전체의 계약 일치와 Omniverse 전용 추가 모델 허용을 반영했다. 구현 및 실제 통신 검증은 미착수다.

## 2026-12-18 — M3 Soft ESC 출력 Watchdog 만료 및 복구 합의

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 가상축 Fault 유지와 Remote I/O 최신 출력 즉시 적용(방안 A)을 구분했다. 복구 후 실린더는 가상축 Reset과 독립적으로 동작할 수 있다.
- 기존 RF-018의 상태 처리와 달리 M3에서는 통신 장애 시 B10도 해제한다. 구현 및 실통신 시험은 미착수다.

## 2026-12-18 — M3 Soft ESC 통신 Timeout과 재시도 정책 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)에 정상 출력 감시 500 ms, 최초 출력 대기 5,000 ms, 세션 요청·재연결 공통 간격 1,000 ms를 기록했다. 재시도 가능 사유는 횟수 제한이 없으며 6개 구성 오류는 자동 재시도를 중단한다.
- [프로젝트 계획](project-plan.md)에 기존 로컬 IPC 설정과의 구분, 외부 모델 설정 검증 및 시간 경계 시험을 반영했다. M3 구현과 실제 UDP 연동 검증은 미착수다.

## 2026-12-18 — M3 최초 연결·재연결 시 Omniverse 출력 우선 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)에 최초 데이터 교환 순서를 명시하고 [ADR-013](Design/ADR-013-drive-model-interface.md)과 [프로젝트 계획](project-plan.md)의 입력 전송 조건을 맞췄다.
- Omniverse는 첫 입력을 기다리지 않고 현재 출력을 주기 송신한다. Soft ESC는 `READY`에서 입력을 보류하고 첫 유효 출력 전체를 확인한 뒤 `ACTIVE`부터 입력을 보낸다. 최초 출력 대기 5,000 ms와 정상 Watchdog 500 ms를 구분한다.
- Linux M3 작업 트리에 보류했던 세션 페이로드, Watchdog 및 Timeout·재시도 결정도 반영했다. 문서 변경이며 실제 UDP 연동은 미검증이다.

## 2026-12-18 — M3 주기 교환과 짧은 신호 처리 합의 · TD-009 등록

- [ADR-012](Design/ADR-012-external-model-interface.md)에 매 주기 비동기 전송, 양방향 WD 진행 감시와 만료 시 세션 무효화·주기 송신 중단을 반영했다. 통신 복구만으로 기존 운전을 재개하지 않는다. WD의 바이너리 배치는 미확정이다.
- [ADR-013](Design/ADR-013-drive-model-interface.md)에 공통 어댑터가 축별로 모델 입력 B7을 최소 ON/OFF 각 100 ms(초기값), Homing 중 실제로 관측한 B15 OFF를 당시 최소 3 EtherCAT 사이클 유지하도록 기록했다. 이후 [RF-028](RF/RF-028-device-profile-runtime.md) 논의에서 축별 TON 방식으로 변경했다. OFF는 즉시 반영하고 ON은 실제 시간으로 100 ms 연속 유지된 뒤 반영한다. 일반 명령 FIFO는 두지 않는다.
- Motion Server TD-058 개발 작업 트리의 명령 처리 코드와 F-KR 코어를 이용한 오프라인 비교에서 8 ms PDO, 20 ms 모델 입력 관측, 시작 위상 0~19 ms의 20개 조건을 시험했다. PP는 20개 모두 Ack를 확인했다. 기존 2사이클 B7 요청은 4개 조건에서 관측되지 않았다. 이 결과는 변경 전 비교이며 실제 UDP 손실률이나 M3 연동 검증 결과가 아니다.
- B7 High 유지 중 새 Fault를 주입하면 다시 해제되는 현행 코어 동작을 재현했다. [TD-009](TD/TD-009-f-kr-fault-reset-rising-edge.md)에 F-KR 직선·회전 FMU의 상승 에지 처리와 회귀 조건을 등록했다. TD-003의 완료 상태는 유지한다. 이번 작업은 설계 문서와 TD 등록까지이며 코드·FMU·운영 설정 변경은 없다.

## 2026-12-18 — M3 공통 헤더 26바이트와 Watchdog Counter 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 방안 A를 반영했다. 앞선 24바이트 설계를 대체한다. 모든 메시지의 오프셋 24에 UInt16 `watchdog_counter`를 추가하고 페이로드 시작을 26으로 변경했다.
- 새 세션의 초기값, 세션 메시지와 첫 입력 전 출력은 0이다. 첫 입력은 1, 반환은 마지막 유효 입력 + 1이며 새 입력이 없으면 반환값을 유지한다. 65535 다음은 0이다. 양쪽 모두 정상 교환 중 실제 경과 시간 500 ms를 감시한다. 최초 감시 시작 시점은 후속 논의로 남겼다.
- 헤더 표에 따른 오프라인 직렬화로 7개 필드의 위치와 길이, Little Endian, 세션 요청 117바이트·성공 26바이트·거부 29 + 이름 길이, 3축·실린더 2개 입력 462바이트·출력 168바이트를 대조했다. 반환값 반복과 순환 예시도 확인했다. 구현 코드 변경이나 실제 UDP 연동 시험은 수행하지 않았다.

## 2026-12-18 — M3 양방향 Watchdog 감시 시작 시점 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 최초 연결·재연결의 타이머 시작 조건을 기록했다. Omniverse는 세션 수립 성공 응답 최초 송신부터 첫 유효 입력을, Soft ESC는 해당 응답 최초 수락부터 첫 유효 출력을 각각 5,000 ms 동안 기다린다.
- 500 ms 감시는 Soft ESC의 첫 입력 송신 시점과 Omniverse의 첫 유효 입력 수신 시점에 각각 시작한다. 첫 입력 유실, WD 0 반복, 중복 수립 요청과 응답을 검증 항목에 반영했다. 설계 문서 변경이며 실제 UDP 연동은 미검증이다.

## 2026-12-18 — M3 세션 경합과 지연 요청 처리

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 기존 세션 유지, 동일 요청 재응답, 구성 변경 거부, 다른 ID의 경합 처리 및 종료된 ID의 10초 보관을 반영했다. 문서만 변경했다.

## 2026-12-18 — M3 Remote I/O 입출력 계약과 OP 이탈 시 출력 처리

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 복동 실린더 및 아날로그 지연 모델의 입출력을 기록했다. OP 이탈 시 해당 station의 DO OFF·AO raw 0을 적용하고 모델 계산은 유지한다.
- CPX 인터페이스의 SAFE-OP 설명과 모듈 ESI의 장애 시 기본값을 구분했다. 설계 문서 변경이며 실기기 출력 및 M3 연동은 미검증이다.

## 2026-12-21 — Soft ESC Time Gearing 우선순위와 독립 시간 관리 후속 검토

- [프로젝트 계획](project-plan.md)에 현행 로컬 축·I/O의 시간 처리와 M3 Time Gearing의 미결 사항을 기록했다. 배율 제어에 집중하고 EtherCAT·DC와 통신 감시는 기존 실제 시간 기준을 유지한다.
- Simulation Time Manager 인계 내용과 잠정 4단계를 별도 후속 논의로 보관했다. 시간 이동·기준점 변경·상태 복원 및 AI 실험은 이번 구현 범위에서 제외했다. 신규 ADR이나 RF 확정, 소스 및 운영 설정 변경은 없다.

## 2026-12-21 — M3 Time Gear 설정 경로 합의

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 방안 A를 반영했다. Orchestrator가 요청한 배율을 Soft ESC가 관리하고 Omniverse가 모델 시간에 적용한다.
- [ADR-013](Design/ADR-013-drive-model-interface.md)과 [DT Demo 요구 대조](DT-demo-gap-analysis.md)의 설정 경로를 맞췄다. 구체적인 인터페이스와 적용 확인 절차는 미정이며 구현과 장치 설정은 변경하지 않았다.

## 2026-12-21 — M3 가상장치 공통 Time Gear 설정

- [ADR-012](Design/ADR-012-external-model-interface.md), [프로젝트 계획](project-plan.md)과 [DT Demo 요구 대조](DT-demo-gap-analysis.md)에 가상축·가상 Remote I/O 전체가 같은 Soft ESC 전용 OD 설정을 공유하는 원칙을 반영했다. 한 장치에서 SDO로 요청하고 다른 가상장치에서도 요청과 적용 결과를 구분해 확인한다.
- 세부 OD 정의와 UDP 메시지 형식은 미확정이다. 문서만 변경했으며 구현 및 통신 시험은 진행하지 않았다.

## 2026-12-21 — M3 Time Gearing 제어와 실행 책임 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)에서 앞선 배율 전달안을 갱신했다. Soft ESC가 전체 가상장치의 배율을 자동 제한하고 누적 목표 Step을 계산한다. Omniverse는 고정 간격으로 실행해 완료 Step과 실행 시간을 반환한다.
- [ADR-009](Design/ADR-009-product-scope-and-boundaries.md), [ADR-013](Design/ADR-013-drive-model-interface.md), [프로젝트 계획](project-plan.md), [DT Demo 요구 대조](DT-demo-gap-analysis.md)의 책임 경계를 맞췄다. Omniverse 환경에서 ovFMI 공개 API를 활용하며 FMU에 시간 제어 신호를 추가하지 않는다.
- Linux의 FMU 5개에 포함된 modelDescription.xml과 현행 호출 간격을 대조했다. 서로 다른 고정 Step을 요구할 때의 동기화 방식은 미결이다. 구현 변경과 Omniverse 실행 시험은 진행하지 않았다.

## 2026-12-21 — M3 외부 Communication Step 2 ms 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 가상축과 Remote I/O의 공통 Step을 2 ms로 확정했다. FMU 내부 계산 주기는 모델에 맡기고 Time Gearing은 누적 목표 Step 수로 제어한다.
- 누적 목표와 패킷 누락 예시를 2 ms 기준으로 갱신했다. 기존 로컬 실행 코드는 유지했다. ovFMI 연동과 모델별 2 ms 동작 검증은 남아 있다.

## 2026-12-21 — 기동 Benchmark 및 고정 운전 배율

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에서 운전 중 자동 배율 조정안을 대체했다. 별도 기동 Benchmark로 세션 상한을 정하고 운전 초기 상태를 복원한다. 최대 배율 초과 요청은 SDO Abort로 거부한다.
- 계측은 누적 목표 Step, 완료 Step, 실행 시간을 사용한다. 지속적인 성능 부족은 공통 Model Execution Fault로 처리하며 Watchdog 장애와 구분한다. 운전 중 자동 감속·복귀와 Fault 자동 해제는 허용하지 않는다.
- Benchmark 세부 순서·수치와 모델 재초기화 방법은 제안 단계다. 문서만 변경했다.

## 2026-12-21 — M3 프로세스 구성과 Device Profile Runtime 명칭 확정

- [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 EtherCAT Slave(C++)와 Device Profile Runtime(Python)의 분리 및 내부 IPC 유지 결정을 반영했다. 장치 프로파일·공통 어댑터·시간 관리·외부 모델 통신은 Python 프로세스가 담당하고 Omniverse가 동작 모델을 실행한다.
- 기존 v1.0의 Functional Model Host 설명과 실행 코드는 유지했다. 모듈별 상세 사양은 구현 단계에서 정한다.

## 2026-12-21 — M3 아키텍처 리뷰 및 시험 환경 논의

- [ADR-012](Design/ADR-012-external-model-interface.md), [ADR-013](Design/ADR-013-drive-model-interface.md), [ADR-008](Design/ADR-008-diagnostic-fault.md)에 장애 시 이전 운전 취소·자동 재개 방지, 배율과 무관한 필수 전이 관측, 장치 Fault와 공통 Step 실행 장애의 구분을 반영했다.
- Benchmark 결과의 유효 범위를 모델 실행 환경으로 명확히 했다. 3축·실린더 2개 예시에서 실행 정보를 포함한 UDP 페이로드는 입력 470바이트, 출력 184바이트다. DT Only / Sync 배율 허용 정책은 Orchestrator가 담당한다.
- [프로젝트 계획](project-plan.md)에 Motion Server의 Windows 선행 검증 및 Linux 이전 순서와 FMU 5개의 자료형·OS 제약을 기록했다. 시험 호스트 선정은 논의 중이다. 구현·이미지 빌드·운영 설정 변경이나 물리 연동 시험은 진행하지 않았다.

## 2026-12-21 — Edge-ubuntu의 M3 시험용 EtherCAT 포트 확정

- [프로젝트 계획](project-plan.md)에 기존 DT Demo용 `enp1s0`와 M3 시험용 `eno1`을 구분했다. 관리 주소 `192.168.5.92`의 현재 SSH 및 DT Demo Workstation 방향 경로는 추가 NIC `enx00e04c5347b8`에서 확인했다.
- Windows 전용 NIC와의 직결 및 실제 통신은 시험 전에 확인한다. 운영 설정, 배선, Docker 실행 상태는 변경하지 않았다.

## 2026-12-21 — M3 시험용 FMU Runtime Emulator 배치

- [프로젝트 계획](project-plan.md)에 Windows Motion Server와 Edge-ubuntu의 Soft ESC M3·FMU Runtime Emulator 구성을 반영했다. 두 시험 컨테이너는 호스트 내부 UDP로 연결한다. 운영 Soft ESC는 기존 `enp1s0` 구성을 유지한다.
- Windows 노트북의 격리된 Linux Docker에서 FMPy로 기존 FMU 5개를 2 ms 간격으로 실행했다. F-KR 직선·회전축 Homing과 PP, 실린더 전진·후진, 아날로그 지연 및 Copley 대기 상태를 확인했다. 이 결과는 FMU 단독 실행 검증이며 Edge-ubuntu의 M3 컨테이너 배포, UDP·EtherCAT 및 실제 Omniverse 연동 검증은 남아 있다.

## 2026-12-21 — M3 구현 작업 등록

- [RF 목록](RF/README.md)에 [RF-026](RF/RF-026-external-model-communication.md)~[RF-034](RF/RF-034-omniverse-runtime-integration.md) 9건을 예정으로 등록했다. [프로젝트 계획](project-plan.md)에 4단계 선행 관계와 검증 목표 6개를 반영했다.
- [ADR-012](Design/ADR-012-external-model-interface.md)와 [ADR-013](Design/ADR-013-drive-model-interface.md)에 구현 항목을 연결했다. [RF-029](RF/RF-029-cia402-drive-common-adapter.md)의 B7 전달 검증과 [TD-009](TD/TD-009-f-kr-fault-reset-rising-edge.md)의 FMU 코어 수정 책임을 구분했다.
- 통신 모듈 경계와 미결 패킷 계약은 RF-026 착수 전에 검토한다. 이번 작업은 문서 등록에 한정하며 v1.0 운영 환경과 기존 RF·TD 상태는 유지했다.

## 2026-12-21 — M3 제품명과 외부 실행 정보 확정

- M3 제품명을 **Device Twin Coupler(DTC)**로 결정했다. [제품 경계](Design/ADR-009-product-scope-and-boundaries.md)와 M3 문서에 반영했다. 기존 Soft ESC v1.0의 명칭과 운전·검증 이력은 보존했다.
- [ADR-012](Design/ADR-012-external-model-interface.md)와 [RF-026](RF/RF-026-external-model-communication.md)에 `simulation_id`, `simulation_status`, `simulation_error_code`를 반영했다. 출력 공통 정보가 16바이트에서 28바이트로 증가해 3축·실린더 2개 예시의 전체 출력은 196바이트다.
- 다음 논의는 기동 Benchmark와 운전 초기화 절차다. 이번 변경은 설계 문서에 한정하며 패킷 구현과 운전 환경은 변경하지 않았다.

## 2026-12-21 — RF-026 통신 모듈 구현 및 검증

- [RF-026](RF/RF-026-external-model-communication.md)의 별도 통신 모듈과 세션·Watchdog·제어 작업을 구현했다. 이름과 방향별 길이를 검증하고 전체 이미지 단위로 교환한다.
- [검증 기록](Validation/RF-026/2026-12-21-udp.md) 기준 자동 시험 31건을 3회 통과했다. 별도 프로세스에서 실제 UDP로 3축·실린더 2개 신호를 교환했다. 기존 통합 시험의 실패·오류 목록은 기준 커밋과 동일했다.
- 운영 버스와 컨테이너는 변경하지 않았다. 실제 M3 FMU 계산 및 EtherCAT 연동은 RF-027 이후에 진행한다.

## 2026-12-21 — RF-027 FMU Runtime Emulator 1~4단계

- [RF-027](RF/RF-027-fmu-runtime-emulator.md)에 모델 구성, FMU별 호환 범위, 대표 동작 Benchmark와 운전용 재생성, 5단계 구현 계획을 기록했다.
- 기존 Linux FMU 5종을 2 ms 공통 Step으로 실행하고 모의 DTC와 UDP로 연동했다. [검증 기록](Validation/RF-027/2026-12-21-emulator.md)에 설정·단위·시계·재생성·장애 시험 결과와 재현 절차를 남겼다.
- 운영 컨테이너와 EtherCAT 버스를 변경하지 않았다. 5단계 Docker 통합 검증은 후속 작업이다.

## 2026-12-21 — RF-027 Docker 통합 검증 및 완료

- [RF-027](RF/RF-027-fmu-runtime-emulator.md)의 전용 이미지·Compose·운영 스크립트와 Linux 호스트용 모의 DTC 검증 도구를 추가했다. 로컬 UDP로만 시험했으며 FMU와 모델 설정은 읽기 전용으로 연결했다.
- [검증 결과](Validation/RF-027/2026-12-21-docker.md) 기준 컨테이너 자동 시험 51건을 통과했다. 혼합 5종의 5분 연속 운전과 1축·3축·혼합·DT Demo 구성의 재기동을 확인했다.
- 운영 Soft ESC와 Motion Server는 그대로 유지했다. 시험용 컨테이너와 전용 네트워크를 정리했다. 다음 작업은 [RF-028](RF/RF-028-device-profile-runtime.md)이다.

## 2026-12-21 — RF-028 주기 IPC와 UDP 송신 정책

- [RF-028](RF/RF-028-device-profile-runtime.md)과 [ADR-012](Design/ADR-012-external-model-interface.md)에 따라 기존 마스터 주기 단위의 입력 전달을 독립 고정 주기 IPC의 최신 스냅샷 방식으로 변경했다. IPC 간격 2 ms는 시험 후보로 두었다.
- `ACTIVE`에서 유효한 주기 IPC 요청마다 입력 이미지 한 건을 송신한다. 수신은 비동기로 유지한다. IPC 회차를 건너뛰거나 개별 SDO를 처리할 때는 입력을 송신하지 않는다. 관련 시험 기준을 추가했으며 구현과 통합 검증은 진행 전이다.

## 2026-12-21 — RF-028 Device Profile Runtime 1~4단계

- [RF-028](RF/RF-028-device-profile-runtime.md)에 다섯 단계의 구현 계획을 기록했다. 장치 OD와 저장 기능을 로컬 FMU 실행에서 분리했다. 축과 CPX의 최신 이미지를 C++에서 한 요청으로 묶고 Python에서 RF-026 UDP 통신 모듈과 연결했다.
- [전용 Docker 구성](../dtc/README.md)과 자동 시험을 추가했다. 물리 NIC 없이 KickCAT 프레임과 SDO, IPC 지연 및 누락, 장치·세션 Watchdog, 외부 실행부 지연 기동과 재연결을 검증했다. 수신 중단 중에도 KickCAT 내부 Watchdog이 동작하도록 수정했다.
- [시험 결과](Validation/RF-028/2026-12-21-runtime.md)는 RF-028 14건, C++ 8건, 기존 M3 51건, 단위 시험 164건 통과다. 운영 Soft ESC와 Motion Server는 재시작하지 않았다.
- 1~4단계 종료 시점에는 Windows Motion Server와 전용 eno1 직결 후 WKC와 IPC 1·2·4 ms 후보를 비교하는 5단계가 남았다.

## 2026-12-21 — RF-028 5단계 물리 EtherCAT 시험

- [RF-028](RF/RF-028-device-profile-runtime.md) 1~4단계를 `4ef907f`로 푸시한 후 Windows 내장 NIC와 Edge-ubuntu의 `eno1`을 직결했다. 시험용 Motion Server의 CPX 모듈 간격을 `0x0010`으로 맞춰 가상축 3개와 CPX 1개가 OP에 진입했다.
- Emulator 지연 기동·정지·재연결 시험 19,500주기 모두 WKC 12/12였다. 통신 단절로 발생한 세 축의 Fault는 재접속 후에도 유지됐다. 모델 Step은 0이었고 이동 명령은 보내지 않았다.
- IPC 1·2·4 ms 조건을 두 회씩 비교하고 [5단계 결과](Validation/RF-028/2026-12-21-physical.md)에 기록했다. 2 ms에서 WKC는 17,500회 모두 정상이었고 IPC 건너뜀은 3회였다. 4 ms 첫 시험에서 수신값 `-1`이 한 번 발생했다. 다음 주기에 복귀했고 재시험에서는 재현되지 않았다.
- 운영 Master의 WKC는 비교 전·중·후 상태 조회에서 24/24였다. Windows 시험 서버와 시험 컨테이너만 종료하고 시험 설정을 2 ms·디버그 OFF로 복원했다.

## 2026-12-21 — RF-028 완료

- [RF-028](RF/RF-028-device-profile-runtime.md)의 기본 IPC 주기를 실제 시간 기준 2 ms로 확정했다. M3 설정에서 `DEVICE_SIMULATOR_IPC_PERIOD_US`를 생략하면 2000 µs를 적용하고 명시한 값은 유지한다. EtherCAT 주기와 Simulation Step은 독립적으로 동작한다.
- [기본값 회귀 시험](Validation/RF-028/2026-12-21-runtime.md)을 추가했다. DTC 이미지 빌드 중 15건이 통과했고, 설정 명시·생략 시 4개 Slave 구성과 Docker 루프백 재연결을 확인했다. 운영 환경은 변경하지 않았다.
- 다음 논의는 [RF-029](RF/RF-029-cia402-drive-common-adapter.md)의 CiA 402 Drive 공통 어댑터다.

## 2026-12-21 — RF-029 Homing 상태 계약과 Motion Server TD-061 연계

- [ADR-013](Design/ADR-013-drive-model-interface.md)과 [RF-029](RF/RF-029-cia402-drive-common-adapter.md)에 모드 6의 정상 종료 조건 B13=0·B12=1·B10=1을 반영했다. B15는 참조 유효성만 표시한다. 기존 B15 전이 보존과 ON 지연 결정을 대체한다. B7 Fault Reset 정책은 유지한다.
- [변경 전 F-KR FMU 시험](Validation/RF-029/2026-12-21-homing-baseline.md)에서 직선·회전축 모두 완료 시 `0x8427`을 확인했다. 준비·중단과 진행 상태도 구분되지 않았다.
- 한 Step 완료, 여러 Step의 최종 결과만 수신, 지연된 Start와 이전 완료값을 각각 시험 대상으로 정했다. RF-029 구현과 Motion Server TD-061 연동 시험은 진행 전이다.

## 2026-12-21 — RF-029 FMU 버전 구분과 TD-010 등록

- [RF-029](RF/RF-029-cia402-drive-common-adapter.md)에 F-KR 모델 버전과 파일명 구분을 확정했다. v1 파일은 이름과 내용을 보존하고 M3 직선·회전 FMU에는 `-v2-linux.fmu`를 사용한다. DTC 설정과 인스턴스 이름은 유지한다.
- [TD-010](TD/TD-010-f-kr-homing-statusword.md)에 직선·회전 FMU의 Homing 상태 생성을 별도로 등록했다. [TD-009](TD/TD-009-f-kr-fault-reset-rising-edge.md)의 B7 상승 에지 처리와 구분하며, Motion Server TD-061과의 연동은 RF-029에서 확인한다.
- v1 유지보수 기준 태그 생성, v2 구현과 재빌드, 연동 검증은 남아 있다.

## 2026-12-21 — TD-010 직선·회전축 FMU 수정 완료

- [RF-029](RF/RF-029-cia402-drive-common-adapter.md)의 5단계 구현 계획을 확정했다. 운영 v1 소스를 `f-kr-cmmt-v1` 로컬 태그로 보존하고 직선·회전 FMU 및 빌드 기록의 일치를 확인했다.
- [TD-010](TD/TD-010-f-kr-homing-statusword.md)을 완료했다. v2 입력명 세 개와 Homing 상태를 변경했다. [시험 기록](Validation/RF-029/2026-12-21-td-010-homing.md)에 최초·재Homing, PP Ack, 중단, 오류 모의 조건 및 Docker 회귀 결과를 남겼다. 빌더에서 누락된 IPC 주기 시험 실행 파일도 빌드 대상에 추가했다.
- RF-029는 2단계 진행 중이다. 다음은 [TD-009](TD/TD-009-f-kr-fault-reset-rising-edge.md)의 B7 상승 에지 처리다. 운영 컨테이너와 기존 Emulator 프리셋은 유지했다.

## 2026-12-21 — TD-009 — F-KR CMMT v2 Fault Reset 수정

- [TD-009](TD/TD-009-f-kr-fault-reset-rising-edge.md)를 완료했다. 축마다 이전 Controlword와 관측 여부를 저장하고, Fault 상태에서 B7 상승 에지에 한 번만 Reset을 허용한다. 기동 High 및 High 유지 중 재발한 Fault는 해제되지 않는다.
- [검증 기록](Validation/RF-029/2026-12-21-td-009-fault-reset.md)에 직선·회전축의 Fault 주입, 재시도, 재활성화 후 이전 명령 취소와 두 v2 FMU의 회귀 결과를 기록했다. v1 FMU와 운영 컨테이너는 유지했다.
- [RF-029](RF/RF-029-cia402-drive-common-adapter.md) 1~2단계 완료. 다음 단계에서 Emulator Wrapper와 DTC 공통 어댑터를 연결한다. 실제 시간 기준 B7 ON·OFF 유지와 물리 통신은 해당 단계 이후에 확인한다.

## 2026-12-21 — Soft ESC 로컬 Docker 빌드의 F-KR CMMT v2 적용

- 운영 이미지에 적용한 [TD-010](TD/TD-010-f-kr-homing-statusword.md)과 [TD-009](TD/TD-009-f-kr-fault-reset-rising-edge.md)를 재빌드 후에도 유지하도록 `build.sh`와 `start.sh --build`의 공통 Dockerfile을 변경했다. 빌드 시험과 최종 이미지가 같은 직선·회전 v2 FMU를 사용한다. 로컬 어댑터에 v2 입력명과 Homing 완료 조건을 적용했다. 기존 `f_kr_cmmt` 설정과 외부 M3 Emulator 프리셋은 유지했다.
- Edge-ubuntu에서 별도의 Compose 프로젝트, 격리 네트워크, 운영 설정·저장 데이터 사본으로 두 빌드 경로를 검증했다. 직선 3축과 CPX 1대가 정상 기동했고 직선·회전 FMU의 SHA-256이 각각 운영 v2와 일치했다. 직선 3축과 별도 회전축의 Homing, PP, 재Homing도 통과했다.
- 시험용 컨테이너와 네트워크는 정리했다. 운영 컨테이너를 재시작하거나 실제 EtherCAT 버스에 명령을 보내지 않았다.

## 2026-12-21 — RF-029 — 3단계 Emulator Wrapper와 DTC 공통 어댑터

- [RF-029](RF/RF-029-cia402-drive-common-adapter.md) 3단계를 완료했다. F-KR 두 프리셋은 v2 전용이다. Wrapper는 축 종류, FMI 메타데이터와 공통 입출력을 검증한다. DTC는 Master의 OD를 보존하고 모델 입력의 B7에만 축별 최소 100 ms ON·OFF를 적용한다.
- [시험 결과](Validation/RF-029/2026-12-21-drive-adapter.md)에 OD 변환, 패킷과 실제 FMU의 왕복, Copley 제한 범위, 단독 이미지 회귀와 로컬 UDP 결과를 기록했다. 기존 UDP 형식과 운영 설정은 유지했다.
- 다음은 4단계 Docker 자동 통합 시험이다. Motion Server TD-061과 실물 버스 연계는 5단계에 진행한다.

## 2026-12-21 — RF-029 — 4단계 Docker 드라이브 통합 시험

- [시험 스크립트](../scripts/docker/dtc/test-drive.sh)를 추가했다. DTC 회귀 19건과 4축 단독 시험, Motion Server `6d68ef6`의 TD-061 처리 함수를 연결한 시험이 통과했다. PP·PV·Jog·정지, Homing, Fault Reset과 Copley 제한 범위를 검증했다. 정식 F-KR v2 두 축과 한 Step 완료·Fault 주입용 시험축을 구분했다.
- [검증 기록](Validation/RF-029/2026-12-21-docker-drive.md)에 B4 처리 지연과 이전 완료 패킷 재전송 결과를 남겼다. PP·PV 복귀 후 즉시 재요청은 정상이다. 이전 모드를 Homing으로 강제하고 직전 B4 해제가 모델에 반영되기 전에 다시 요청한 경우에는 새 계산 없이 완료됐다. 준비 상태 확인 뒤 재요청한 비교 시험은 통과했다.
- [RF-029](RF/RF-029-cia402-drive-common-adapter.md)는 진행 중이다. 같은 모드 재요청 경계의 지원 범위와 5단계 Windows Motion Server 물리 시험이 남았다. 운영 컨테이너와 제품 코드는 변경하지 않았다.

## 2026-12-22 — RF-029 — 5단계 Windows Motion Server 물리 연동 및 완료

- [RF-029](RF/RF-029-cia402-drive-common-adapter.md) 5단계를 진행했다. Windows TD-061 서버와 Edge-ubuntu 전용 `eno1`에서 외부 F-KR v2 직선축 1대의 PP·PV·Jog, Stop·Disable, 재활성화를 검증했다. RF-031 적용 전 시험 시계로 2 ms 단위의 목표 Step을 공급했다.
- [시험 결과](Validation/RF-029/2026-12-22-physical.md)에 Homing 79건의 B4 해제와 PP·PV 복원, 중간 상태를 생략한 재Homing 24건, 활성 세션 중 중복 요청 2건 거부를 기록했다. 모드 6을 유지하며 B4 해제가 모델에 반영되기 전에 다시 요청하는 다른 Master와의 호환성은 후속 검토로 분리했다. DTC 동작을 유지하고 RF-029를 완료했다.
- 세 회차 전체 77,624회 중 WKC 3이 77,623회였다. 1회 `-1`은 다음 주기에 회복했고 원인은 미확정이다. 마지막 정상 조건 재시험은 31,068회 모두 WKC 3이었다. 시험축 정지·Servo Off와 제어권 반납 후 시험 서버 및 컨테이너를 정리했다. 운영 버스와 제품 소스는 유지했다.

## 2026-12-22 — RF-030 — Modular Remote I/O 1~4단계 구현 및 검증

- [RF-030](RF/RF-030-remote-io-common-adapter.md)에 5단계 구현 계획을 반영했다. DTC는 모든 station의 바인딩을 합산해 필수 입력을 검증하고, 기동할 때 인스턴스별 입력·출력 채널을 연결한다. v1.0의 로컬 실행은 유지했다.
- [자동 시험](Validation/RF-030/2026-12-22-remote-io.md) 133건과 [Docker 통합 시험](../scripts/docker/dtc/test-io.sh) 3회가 통과했다. CPX 2대, 실린더 2개, 아날로그 지연 모델 2개로 16 ms 지연과 station별 OP 이탈·복귀를 확인했다. 기존 RF-029 4축 Docker 회귀도 통과했다.
- RF-031 적용 전 시험용 목표 Step을 사용했다. RF-030은 진행 중이며 5단계 Windows Motion Server·IO Control Panel 실회선 시험이 남았다. 운영 컨테이너와 배선은 유지했다.

## 2026-12-22 — RF-030 — 5단계 Windows 물리 연동 및 완료

- [RF-030](RF/RF-030-remote-io-common-adapter.md) 1~4단계를 `934ef16`으로 푸시하고 [5단계 시험](Validation/RF-030/2026-12-22-physical.md)을 진행했다. Windows Motion Server가 최소 1축을 요구해 정지 상태의 가상축 1개와 CPX 2대를 시험 회선에 구성했다.
- Windows IO Control Panel의 Apply 버튼을 자동으로 조작해 실린더별 21회 왕복을 확인했다. 같은 연결에서 AO 16건을 쓰고 교차 연결된 AI의 일치를 확인했다. 서버 수신 26,499주기의 WKC는 모두 9/9였다. 모델 지연은 16 ms이고 Windows PDO에서 관찰한 변화 간격은 19.618~27.905 ms였다.
- 출력 초기화와 조작권 반납 후 시험 서버 및 컨테이너를 종료했다. 제품용 시계는 RF-031에서 다룬다.

## 2026-12-22 — RF-031 Simulation Time Manager 1~4단계

- [RF-031](RF/RF-031-simulation-time-manager.md)에 구현 계획을 반영하고 Device Profile Runtime에 공통 시계, 시작 시 Benchmark 및 실행부별 결과 저장, 가상축과 CPX의 공통 SDO `0x5F00`, 성능 감시를 구현했다.
- [검증 보고서](Validation/RF-031/2026-12-22-time-gear.md)에 자동 시험 144건, FMU 5개를 사용한 Docker 통합 3회와 RF-029·030 회귀 결과를 기록했다. 최초 측정 상한은 3.6~6.2배였다. 0.5·1·2배로 각각 운전하고 PP 중 배율 변경과 지연 장애를 확인했다.
- 운영 회선·컨테이너는 유지했다. 5단계 Windows Motion Server 물리 시험이 남아 RF-031은 진행 중이다. 공통 장애 후 명시적 복구는 RF-032에서 다룬다.

## 2026-12-22 — RF-031 5단계 Windows Motion Server 물리 회선 시험

- DTC `c4e4808`과 Motion Server `6d68ef6`을 시험 전용 회선에 연결해 [공통 배율과 지연 장애](Validation/RF-031/2026-12-22-physical.md)를 검증했다. 축·CPX의 공통 SDO, 0.5·1·2배 운전, PP 도중 변경, 5.9배 상한과 재기동 후 1배 복귀를 확인했다.
- 정상 운전 8,654주기 모두 WKC 9/9였다. CPU 제한 시험 두 번 모두 Warning 약 1초 뒤 공통 실행 Fault가 발생했고 장애 중 6,646주기 전부 WKC 9/9였다. 첫 장애 세션에서 부하 주입 전 WKC -1이 한 차례 발생했다. 다음 주기에 정상 복귀했고 재시험 7,396주기에서는 재현되지 않았다.
- 사전 점검 중 일괄 I/O 요청의 잘못된 필드를 시험 클라이언트에서 수정했다. 제품 코드는 변경하지 않았다. 조작권을 반납하고 시험 서버·컨테이너를 종료했다. 배선과 운영 서비스는 유지했다.
- 2026-12-22 사용자 확인을 거쳐 [RF-031](RF/RF-031-simulation-time-manager.md)을 완료 처리했다. 부하 주입 전의 단발 WKC 불일치는 원인 미확정으로 기록을 유지한다. 다음 작업은 [RF-032 외부 모델 장애 처리 및 복구](RF/RF-032-external-model-fault-recovery.md)다.

## 2026-12-22 — RF-032 외부 모델 장애 처리 및 복구 1~4단계

- [RF-026](RF/RF-026-external-model-communication.md)의 패킷과 제어 명령 3종을 유지하고 실행부 FAULT에서 INITIALIZE를 허용했다. 유지 모델의 READY와 지속 지연 시 미처리 목표 취소 조건을 명시했다.
- [RF-032](RF/RF-032-external-model-fault-recovery.md)에 구현 계획과 DTC 로컬 복구 절차를 반영했다. 통신 복구와 공통 실행 장애 복구를 구분하고 이전 운전 차단, 모델 재생성 후 축별 위치 수락과 보류를 구현했다.
- [검증 보고서](Validation/RF-032/2026-12-22-recovery.md)에 자동 시험 155건, Docker 격리 시험 2,739회 PDO 교환과 RF-031 회귀 결과를 기록했다. 5단계 Windows Motion Server 물리 회선 시험이 남아 진행 중이다.

## 2026-12-22 — RF-032 5단계 Windows Motion Server 물리 회선 시험

- Linux의 RF-032 1~4단계를 `e54df23`으로 커밋하고 원격 브랜치에 반영했다. Windows Motion Server `6d68ef6`과 시험 전용 `eno1`을 연결해 [5단계](Validation/RF-032/2026-12-22-physical.md)를 진행했다.
- PP 이동 중 입력·출력·양방향 단절, 실행부 일시정지, CPU 부하, 강제 종료 후 재기동을 시험했다. 41,440주기 모두 WKC 9/9였으며 축 Fault 중 20,223주기가 포함된다. 첫 CPU 제한 해제 시 할당량이 유지돼 Fault가 재발했다. 시험 절차 수정 후 전 항목을 다시 검증했다.
- 실행부 출력만 끊었을 때 마지막 관측 위치와 복구 위치가 두 번 모두 1.25 mm 달랐다. 축 Fault를 유지한 채 복구 위치에서 정지했고 새 운전 명령 전에는 이동하지 않았다. 운영 서비스는 유지하고 시험 자원만 정리했다.
- 2026-12-22 사용자 확인을 거쳐 [RF-032](RF/RF-032-external-model-fault-recovery.md)를 완료했다. 다음 작업은 [RF-033 M3 EtherCAT 시스템 통합 검증](RF/RF-033-m3-ethercat-integration.md)이다.

## 2026-12-22 — TD-011 I/O 동작 모델별 Watchdog 등록

- DT 모드에서 Loader 1 수동 Load 지령이 500주기 유지되는 동안 WKC 24/24, DO `0x0A`, DI `0x09`가 관측됐다. 두 작업 스레드 후보 중 하나의 CPU 사용 시간이 121초간 증가하지 않았다. 실제 대기 원인은 미확정이다.
- [TD-011](TD/TD-011-io-model-step-watchdog.md)에 모델별 마지막 정상 Step 완료 기준, 정상 일시정지 제외 조건 및 장애 격리 검증 항목을 등록했다. 구현은 미착수다.

## 2026-12-23 — TD-011 Loader 정지 및 공통 응답 시간 초과 분석

- [TD-011](TD/TD-011-io-model-step-watchdog.md)에 Edge #2의 OS 정체, Time Gear 시험 병행, F-KR v2 변경 범위 및 별도 오류 주입 결과를 기록했다. 운영 장애의 원인은 미확정이다.
- 원본 로그 40건을 대조했다. 12월 23일 두 오류의 대상은 공통 `model_host`였다. Slave와 Model의 로그 시각 차이는 Docker 기록 기준으로 각각 15.929초, 24.449초였다. 22일 Loader 1 단독 정지와 별도 사건으로 추적한다.
- 기존 SSH의 `Ctrl+C` 무응답과 과거 RT 튜닝 이력을 추가하고 스레드별 최소 계측 및 일반 Ubuntu 커널 재설치 후 비교 계획을 정리했다. 원인 미확정, 비교 시험 미실시, Watchdog 구현 미착수다.

## 2026-12-23 — RF-035 DTC 제공 Omniverse 범용 Extension 등록

- [ADR-012](Design/ADR-012-external-model-interface.md)에 동일 PC 배치와 기존 RF-026 UDP 유지 결정을 기록했다. Device Profile Runtime과 Simulation Time Manager는 DTC 컨테이너에 유지한다.
- [RF-035](RF/RF-035-dtc-omniverse-extension.md)를 예정으로 등록했다. DTC가 Extension을 개발·배포하고 Omniverse 프로젝트는 FMU·USD·기구 모델을 연결한다. RF-033과 RF-035는 병행 가능하며 RF-034에서 실제 실행 결과를 에뮬레이터와 비교한다. 구현과 운영 환경 변경은 없다.
