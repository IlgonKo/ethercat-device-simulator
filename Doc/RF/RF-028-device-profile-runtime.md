# RF-028 — Device Profile Runtime

- 현재 상태: **완료**
- 상태 상세: M3 Phase 2 · 1~5단계 검증 완료 · IPC 기본 주기 2 ms 확정 · 2026-12-21
- 등록일: 2026-12-21
- 선행 작업: [RF-026](RF-026-external-model-communication.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

기존 Functional Model Host의 장치 처리 책임을 Python Device Profile Runtime으로 옮기고 C++ EtherCAT Slave와의 프로세스 분리를 유지한다.

## 구현 범위

- Slave는 ESC·Mailbox·PDO/SDO 전송과 PDO 매핑 검증·저장을 유지한다. Python은 장치별 단일 OD, 파라미터 저장·복원, 채널 바인딩, 공통 어댑터, 진단과 외부 통신을 관리한다.
- 비동기 IPC 실행 시점에 전체 가상축과 Remote I/O의 최신 Process Image를 한 번에 전달한다. 같은 완료 Step의 전체 피드백을 함께 교체하고 지연 중에는 직전 유효값을 유지한다.
- M3 경로에서 로컬 FMU 실행 의존성을 제거한다. 기존 v1.0 병행 지원 여부와 별개로 운영 이미지와 시험 이미지·Compose 프로젝트·설정·저장소를 분리한다.
- 외부 실행부 설정을 독립적인 DTC 환경 설정에 반영한다. 기존 로그 범주와 진단 체계를 재사용한다.

## v1.0 IPC

- [RF-011 계측](../Validation/RF-011/RF-011-role-index-20261020.md)에서 OD role 조회를 인덱스로 최적화했다. 이때 여러 축의 IPC 요청을 하나로 합치지는 않았다.
- [RF-018](RF-018-diagnostic-fault.md)에서 EtherCAT 스레드의 응답 대기를 제거했다. [C++ IPC 작업 스레드](../../src/ethercat_slave/ipc/async_model_client.h) 하나가 공용 Unix 소켓에서 요청을 순차 처리한다. [Slave의 PDO 처리](../../src/ethercat_slave/main.cc)는 축별로 미완료 요청을 최대 하나씩 관리한다. CPX는 별도 8 ms 주기로 전체 station을 한 요청에 담는다.

## 축·I/O 주기 데이터의 일괄 IPC — 설계 합의

- C++ Slave와 Python Device Profile Runtime 사이의 기존 비동기 Unix 도메인 소켓과 JSON 형식을 유지한다. M3의 주기 데이터 요청 단위는 **동일한 시점에 확보한 전체 가상축과 Remote I/O의 최신 Process Image 스냅샷 한 건**이다. 축별 `exchange` 및 별도 8 ms 주기의 `io_exchange`를 이 경로로 합친다. SDO는 개별 요청·응답으로 유지한다.
- C++은 기존 PDO 매핑으로 해석한 OD 값과 I/O station 데이터를 묶는다. 매핑 정의와 저장 책임은 Slave에 유지한다. Python은 장치별 단일 OD와 채널 바인딩을 사용하며 외부 실행부의 응답을 기다리지 않고 최신 유효 피드백 전체를 한 건으로 반환한다. 외부 UDP 송수신에는 [RF-026](RF-026-external-model-communication.md)의 통신 모듈을 사용한다.
- Slave는 같은 완료 Step의 전체 응답을 검증한 뒤 함께 교체한다. 새 피드백이 없거나 응답이 불완전하면 직전 유효 이미지 전체를 유지한다. EtherCAT 프레임 반환은 IPC나 모델 계산을 기다리지 않는다. 명령을 받은 프레임에는 이미 확보한 피드백을 사용한다. 새 결과는 검증을 마친 뒤 이후의 해당 장치 PDO 읽기에 반영한다.

### IPC 실행 정책 — 독립 고정 주기

- EtherCAT Slave는 실제 경과 시간(Control Time)을 기준으로 일정한 간격마다 전체 축·I/O의 주기 IPC를 실행한다. EtherCAT 프레임이 들어오지 않아도 실행하며 수신 횟수, Time Gear 및 동작 모델의 Simulation Step에 따라 간격을 바꾸지 않는다. 스냅샷을 반복 전송해도 새 RxPDO 수신으로 간주하거나 장치 Watchdog을 갱신하지 않는다.
- 주기 IPC 요청은 전체 장치에 대해 동시에 최대 한 건만 허용한다. 예정 시각에 이전 요청이 끝나지 않았으면 해당 회차를 건너뛴다. 밀린 요청을 저장하거나 연속 실행하지 않는다. 이전 요청이 끝난 뒤 다음 예정 시각에 최신 스냅샷을 새로 확보한다. 개별 SDO 요청에는 이 건너뛰기 정책을 적용하지 않는다.
- 주기 IPC 요청의 응답 지연과 건너뛴 회차 수를 성능 통계에 기록한다.

**IPC 기본 주기 — 2 ms**

[물리 시험 결과](../Validation/RF-028/2026-12-21-physical.md)를 검토해 실제 경과 시간 기준 **2 ms**를 기본 주기로 확정했다. M3 전용 `.env`에서 `DEVICE_SIMULATOR_IPC_PERIOD_US`를 생략하면 [설정 모듈](../../src/device_profile_runtime/configuration.py)이 `2000` µs를 적용한다. 양의 정수를 지정하면 해당 간격을 사용하며 빈 값과 0은 거부한다. EtherCAT 주기와 [RF-031](RF-031-simulation-time-manager.md)의 Simulation Step 및 Time Gear는 IPC 주기를 변경하지 않는다.

### DTC의 UDP 입력 송신 — 주기 IPC 요청에 연동

- 최초 연결과 재연결 모두 현재 세션의 첫 유효 `MODEL_OUTPUTS`를 확인한 뒤 `ACTIVE`에서 송신한다. Device Profile Runtime은 **유효한 주기 IPC 요청 한 건당 전체 `MODEL_INPUTS` 이미지 한 건**을 보낸다. DTC에 별도 주기 입력 송신 타이머를 두지 않는다.
- 장치 OD 갱신과 어댑터 변환 후 [Client.cycle(rows, target_step)](../../src/device_profile_runtime/communication/client.py)을 한 번 호출한다. UDP 수신은 독립적으로 계속한다. 새 응답을 기다리지 않고 현재 세션의 최신 유효 출력 전체를 사용해 IPC에 응답한다. 새 출력이 없으면 직전 유효값을 유지하며 장애 시에는 [ADR-012](../Design/ADR-012-external-model-interface.md)의 장애 정책을 적용한다.
- 입력값이 같아도 새 요청이면 송신한다. 첫 입력의 WD는 1이며, 이후 입력 이미지마다 한 번 진행한다. DTCF로 분할한 여러 UDP 데이터그램도 이미지 한 건으로 센다. Time Gear는 송신 횟수를 바꾸지 않는다.
- 건너뛴 IPC 회차, 유효하지 않은 요청, 개별 SDO는 입력 송신이나 WD 진행을 유발하지 않는다. 누락된 회차를 나중에 몰아서 보내지 않는다. 세션·제어 메시지, WD 감시, 외부 실행부의 출력 송신은 독립적으로 동작한다.
- 정상 교환 중 주기 IPC가 멈추면 DTC의 입력 송신도 멈춘다. 외부 실행부는 입력 WD가 실제 시간으로 500 ms 동안 진행하지 않으면 세션을 무효화한다. EtherCAT 수신만 멈춘 경우에는 주기 IPC가 계속될 수 있으므로 장치 Watchdog과 UDP WD를 구분한다.

### 스냅샷 시점과 프레임 처리

- 각 가상장치는 자신의 매핑에 따라 RxPDO를 갱신한다. Slave는 다른 장치의 갱신을 기다리지 않고 각 프레임을 처리·반환한다. 한 프레임의 여러 데이터그램과 여러 프레임으로 나뉜 가상장치 구성을 모두 지원한다.
- IPC 실행 시점에 장치별로 완전히 갱신된 최신 값을 함께 고정한다. **스냅샷 시점은 같고 장치별 최종 수신 시점은 다를 수 있다.** 복사·직렬화 도중 들어온 변경은 다음 스냅샷부터 반영한다. 갱신 도중인 장치의 일부 필드만 노출하지 않는다.
- 예를 들어 축 A의 새 값 A1을 받은 뒤 CPX의 새 값 B1이 오기 전에 스냅샷을 잡으면 (A1, B0)을 보낸다. 이후 A가 그대로이고 B1이 도착하면 다음 스냅샷은 (A1, B1)이다. B0은 직전 유효값이다. OP 이탈, Watchdog 만료 등으로 무효화된 값에는 해당 장치의 상태·장애 정책을 우선 적용한다.
- IPC는 마스터 주기의 시작·종료를 판정하지 않는다. 수신 프레임 수, 누락·중복, Mailbox·DC 처리로 주기 IPC를 추가 실행하지 않는다. IPC 실행 횟수를 EtherCAT 교환 횟수나 동작 모델의 완료 Step 수로 간주하지 않는다.
- TxPDO는 프레임 처리 중 한 버전의 유효 피드백을 사용한다. 프레임 사이에 새 피드백 전체가 게시되면 다음 프레임에서 새 버전을 사용할 수 있다. 동일 마스터 주기의 모든 프레임에 한 버전을 고정하지 않는다.
- 최초 Homing과 재Homing의 Referenced(SW B15) 관측 조건은 [RF-029](RF-029-cia402-drive-common-adapter.md)와 [ADR-013](../Design/ADR-013-drive-model-interface.md)을 따른다. 공통 어댑터는 축별 ON 지연 타이머(TON)를 사용한다. B15가 OFF이면 즉시 OFF를 반영하고 타이머를 초기화한다. ON이 실제 시간으로 100 ms 연속 유지되면 ON을 반영한다. IPC 실행 횟수나 TxPDO 반환 횟수를 세지 않으며 별도 IPC 필드를 추가하지 않는다.

### Fault Reset 누락과 수동 재시도

- Slave는 Controlword의 최신값만 일괄 IPC로 전달한다. Fault Reset(CW B7) 전용 상승 에지 카운터, 변경 이력, 별도 메시지 또는 자동 재전송을 추가하지 않는다.
- 두 스냅샷 사이에 B7이 0 → 1 → 0으로 바뀌면 어댑터는 두 번 모두 0을 볼 수 있다. 이때 Reset은 실행되지 않고 축은 Fault를 유지한다. 사용자는 해당 축의 Statusword(0x6041) B3가 여전히 1인지 확인하고, 원인과 복구 조건을 확인한 뒤 Motion Server에서 수동으로 다시 요청한다.
- 어댑터가 실제 관측한 새 상승 에지에만 [ADR-013](../Design/ADR-013-drive-model-interface.md)의 B7 유지 규칙을 적용한다. IPC 처리 완료만으로 Fault 해제를 판정하지 않는다.

### EtherCAT 장치 동기화와 DTC 일괄 처리의 구분

- **마스터** — [SOEM](https://github.com/OpenEtherCATsociety/SOEM/blob/v1.4.0/soem/ethercatmain.c#L1551-L1599)은 송신한 세그먼트별 인덱스와 버퍼를 추적한다. [IgH](https://docs.etherlab.org/ethercat/1.5/doxygen/domain_8c_source.html)는 도메인에 속한 데이터그램의 처리 결과와 WKC를 집계한다. 이 정보는 마스터 내부에 있다.
- **슬레이브** — 각 ESC는 자신에게 매핑된 영역을 처리하고 데이터그램별로 WKC에 기여한다. 장치 애플리케이션은 설정에 따라 자체 주기, SyncManager 이벤트 또는 DC SYNC 이벤트에 맞춰 데이터를 사용한다. 다른 슬레이브의 수신 완료를 기다릴 필요가 없다. [Beckhoff 장치 동기화 방식](https://infosys.beckhoff.com/content/1033/ethercatsystem/2469122443.html)
- **DTC** — [장치별 RxPDO 판정](../../src/ethercat_slave/process_data/pdo_target.h)과 전체 스냅샷 생성을 분리한다. [데이터그램 헤더](https://download.beckhoff.com/download/document/io/ethercat-development-products/ethercat_esc_datasheet_sec1_technology_2i3.pdf#page=26)의 Idx, M, WKC나 주소 순서로 마스터 주기를 추정하지 않는다. 이 결정은 Slave와 Device Profile Runtime 사이의 IPC에 적용하며 [RF-026](RF-026-external-model-communication.md)의 UDP 메시지 형식과 Watchdog 규칙은 유지한다.

## 장치 설정·저장 및 기동 — 설계 합의

- M3 전용 `.env`는 기존 버스·축·CPX 구성 형식을 유지한다. 축 이름(`DEVICE_SIMULATOR_AXIS_NAMES`)과 직선·회전 구분(`DEVICE_SIMULATOR_AXIS_MODES`)을 유지하고 `DEVICE_SIMULATOR_AXIS_MODELS`는 제거한다. DTC는 인스턴스와 공통 인터페이스·채널 연결을 정의한다. 동작 모델·FMU·프리셋 선택은 [외부 실행부](RF-027-fmu-runtime-emulator.md)가 담당한다.
- 축 파라미터 저장·복원의 기준은 장치 프로파일과 축 인스턴스다. 축 이름으로 저장 파일을 연결하고 직선·회전 모드의 호환성을 검증한다. [기존 저장 구현](../../src/functional_model/storage/parameter_store.py)의 동작 모델 종류에 따른 스키마 선택과 식별 조건은 M3에서 제거한다. PDO 매핑은 기존처럼 Slave가 별도로 저장한다. M3 저장소는 새로 생성하고 v1.0 운영 저장소를 읽거나 변경하지 않는다.
- 로컬 Device Profile Runtime과 장치 OD가 준비되면 외부 실행부의 연결 여부와 독립적으로 EtherCAT Slave를 기동한다. Emulator 또는 Omniverse가 늦게 시작해도 EtherCAT 초기화와 로컬 OD의 SDO 접근을 허용한다. 외부 실행부 연결과 운전 준비가 확인되기 전에는 축 운전을 허용하지 않는다. 세션 수립만으로 운전이나 Enable을 시작하지 않는다. 세부 장애·복구 처리는 [RF-032](RF-032-external-model-fault-recovery.md)에서 다룬다.

## 구현 계획

| 단계 | 구현 범위 | 검증 기준 |
| --- | --- | --- |
| 1. Device Profile Runtime 기반 | 기존 장치 프로파일·OD·파라미터 저장·진단을 재사용하고 로컬 FMU 실행에서 분리한다. M3 전용 설정과 기동 경로를 만든다. | 외부 실행부와 FMU 파일 없이 축·CPX를 구성하고 장치별 OD, SDO 및 저장·복원을 검증한다. |
| 2. C++ 일괄 IPC | 축별 요청과 CPX 전용 루프를 M3에서 독립 주기 스냅샷으로 통합한다. 기존 Slave의 매핑과 개별 SDO 처리를 유지한다. | 모의 상대와 단일·복수 프레임, 원자적 피드백 교체, 지연 시 건너뛰기, 비차단 프레임 반환과 계측을 검증한다. |
| 3. Python Runtime과 UDP | 일괄 IPC 요청을 [RF-026](RF-026-external-model-communication.md) 통신 모듈에 연결한다. 시험용 변환과 모의 실행부로 연결·준비·장애 경계를 검증한다. | 실제 UDP로 송신 횟수와 WD, 최신 출력, 미연결 기동·운전 차단·재연결, SDO 독립성을 검증한다. |
| 4. M3 Docker와 자동 통합 | 전용 이미지·Compose·설정·저장소·실행 스크립트를 구성한다. v1.0 운영 환경을 유지한다. | 물리 Master 없이 두 프로세스와 외부 실행부의 통합·회귀 시험을 수행하고, FMU 미포함과 운영 환경 분리를 확인한다. |
| 5. 물리 EtherCAT | Windows Motion Server와 Edge-ubuntu의 시험 전용 eno1을 사용한다. 실제 배선과 운영 분리를 확인한 후 사용자와 함께 진행한다. | 검색·초기화·SDO·PDO·WKC, 외부 실행부 정지, 운영 영향과 1·2·4 ms 후보별 IPC 지연·누락을 비교한다. 실측을 바탕으로 기본 주기를 2 ms로 확정했다. |

1~4단계는 물리 장치 운전 없이 자동 시험한다. 실제 모델별 상세 변환은 RF-029·030, 배율·목표 Step 산정은 RF-031, 전체 복구 시나리오는 RF-032에서 구현한다. 물리 Master와의 운전 검증은 별도 기록한다.

## 완료 기준

### 1~4단계 자동 시험

아래 결과는 격리된 시험 환경을 기준으로 한다. 시간 제어부는 시험용 목표 Step을 사용한다. 실제 Time Gear는 RF-031에서 검증한다.

- [x] EtherCAT 수신이 없거나 빈도가 달라져도 IPC가 동작하고, 모의 완료 Step과 독립적으로 실제 시간 기준 일정을 유지하는지 확인한다. 반복 스냅샷으로 장치 통신 단절이 가려지지 않아야 한다.
- [x] 이전 주기 요청의 완료를 두 번의 예정 시각 이후까지 지연시킨다. 중복 제출 없이 두 회차가 건너뛰어지고, 다음 예정 시각에 최신 이미지 한 건만 제출되는지 확인한다. 응답 지연과 건너뛴 횟수를 통계와 대조한다.
- [x] 첫 유효 출력 전에는 입력 송신이 없고, `ACTIVE`에서 동일한 값의 유효한 주기 IPC 요청 두 건에 입력 이미지 두 건과 WD 1, 2가 대응하는지 확인한다. 분할 전송에서도 WD는 이미지마다 한 번만 진행한다.
- [x] IPC 회차 건너뛰기·잘못된 요청·개별 SDO로 추가 입력 송신이나 WD 증가가 없고, 다음 유효 요청 때 최신값 한 건만 송신하는지 확인한다. UDP 출력이 지연돼도 IPC 응답을 차단하지 않는다.
- [x] 정상 교환 중 주기 IPC만 정지해 입력 송신 중단과 외부 실행부의 500 ms WD 만료를 확인한다. 재연결 시 첫 유효 출력을 기다리며 과거 입력을 재생하지 않는다.
- [x] 단일 프레임, 여러 데이터그램, 여러 프레임으로 같은 데이터를 전달한다. 모두 갱신된 뒤의 스냅샷이 동일하고 IPC 실행 한 번에 전체 요청·응답이 각 한 건인지 확인한다. SDO는 별도 처리한다.
- [x] 프레임 사이에 스냅샷을 잡아 (A1, B0) → (A1, B1)을 확인한다. 누락·중복, 갱신과 복사의 동시 발생 시에도 부분 갱신이나 프레임에 의한 추가 IPC가 없어야 한다.
- [x] 지연·부분 응답 시 직전 유효 피드백을 유지한다. 프레임 처리 도중 새 응답이 도착해도 한 프레임 안에서 서로 다른 완료 Step의 피드백을 섞지 않는다.
- [x] 모의 동작 모델의 Fault 상태에서 두 스냅샷 사이에 B7 펄스 전체가 지나가도록 한다. 이후에도 SW B3가 1이고 지연된 Reset이나 자동 재시도가 없는지 확인한다. 원인 해소 후 수동으로 다시 요청해 어댑터가 새 상승을 관측하면 Reset이 한 번만 실행되고 성공 시 SW B3가 0이 되는지 확인한다.
- [x] 모의 실행부를 사용해 두 프로세스의 시작·종료, 전체 이미지의 일관된 교체와 지연 중 비차단 응답을 검증한다.
- [x] 기존 동적 PDO 매핑, CPX 고정 PDO, 장치별 OD 독립성 및 저장·복원 회귀 시험을 통과한다.
- [x] 외부 실행부를 정지한 상태에서 Slave 기동, EtherCAT 초기화, 로컬 OD의 SDO 접근 및 축 운전 차단을 확인한다. 이후 외부 실행부가 기동하면 DTC 재시작 없이 연결되고 축이 자동으로 Enable되지 않는다.
- [x] M3 이미지가 로컬 FMU 파일이나 Motion Server 설정 파일 없이 기동한다. 운영 컨테이너와 이름·저장 경로를 분리하고 시험에서는 물리 포트를 열지 않는다.

### 5단계 물리 EtherCAT 시험

- [x] [시험 구성](../project-plan.md)에 따라 Windows 전용 NIC와 Edge-ubuntu `eno1` 직결, 운영 `enp1s0`과의 분리를 확인한다.
- [x] Windows Motion Server로 검색, 초기화, 개별 SDO, PDO 및 WKC를 확인한다. 외부 실행부 정지·재연결 시에도 EtherCAT 통신 유지와 자동 Enable 차단을 확인한다.
- [x] 1·2·4 ms 설정별 IPC 지연과 건너뜀, WKC, 운영 환경 영향을 비교한다.
- [x] 실측 결과를 검토해 제품 기본 주기를 2 ms로 확정하고 설정 생략·명시적 변경·잘못된 입력을 검증했다.

[5단계 물리 검증 보고서](../Validation/RF-028/2026-12-21-physical.md)에 각 조건의 두 차례 실측값과 운영 포트 비교를 기록했다. Windows Motion Server가 3축과 CPX 1대를 OP로 초기화했다. Emulator 지연 기동·정지·재연결 19,500주기 모두 WKC가 12/12였고, 재연결 후 세 축의 Fault가 유지됐다.

정상 연결에서 2 ms 두 회차 모두 WKC가 12/12였다. 약 60초 집계에서 1·2·4 ms의 IPC 건너뜀은 각각 35·3·0회였다. 4 ms 1차에서 `WKC=-1`이 1회 발생하고 다음 주기에 회복했다. 재시험에서는 재현되지 않았다. 이 결과는 외부 실행부가 Step 0을 유지한 통신 시험에 한정된다.

운전 모드별 변환은 RF-029·030, 배율 계산은 RF-031, 장애 상태 전이의 종합 검증은 RF-032에서 다룬다.

## 검증 기록

[2026-12-21 자동 검증 보고서](../Validation/RF-028/2026-12-21-runtime.md) · [물리 EtherCAT 시험](../Validation/RF-028/2026-12-21-physical.md) · [M3 실행 안내](../../dtc/README.md) · [설정 예시](../../dtc/.env.example)

- [C++ 일괄 IPC](../../src/ethercat_slave/ipc/batch.h)와 [실제 시간 기준 일정](../../src/ethercat_slave/ipc/schedule.h), [Python Runtime](../../src/device_profile_runtime/runtime.py), [Docker 구성](../../docker/compose.dtc.yaml)을 구현했다.
- 전용 이미지에 로컬 FMU를 포함하지 않았다. 외부 실행부를 늦게 기동하거나 재시작해도 DTC가 새 세션을 수립했다. 실제 FMU 5개를 사용한 Docker 시험에서 세션 수립 후 운전은 시작하지 않았다.
- 수신이 완전히 중단된 동안에도 KickCAT이 장치 Watchdog을 검사하도록 M3에서 내부 NOP를 처리한다. 실제 프레임 송신이나 RxPDO 갱신은 발생하지 않는다.
