# Device Twin Coupler(DTC) 설계 및 진행 계획

## M3 설계 — 2026-12-23

**Device Twin Coupler(DTC) · Fieldbus Integration & Simulation Time Control**

M3부터 이 제품명을 사용한다. DTC는 실제 제어 시스템과 외부 동작 모델을 공통 EtherCAT 인터페이스로 연결하고 시뮬레이션 시간 진행을 제어한다. Soft ESC v1.0의 릴리즈 기록 및 기존 실행 명칭은 유지한다.

**RF-026~032 완료 · RF-033 검증과 RF-035 개발은 병행 가능 · RF-034에서 실환경 통합 검증.** [ADR-012](Design/ADR-012-external-model-interface.md)에 따라 DTC는 프로파일별 공통 어댑터로 외부 동작 모델을 EtherCAT에 연결한다. Omniverse에서 FMU와 필요한 Wrapper를 같은 시뮬레이션 시간으로 실행한다. 기존 v1.0의 로컬 실행 검증은 유지한다. M3 전환 이후 로컬 실행 경로의 병행 지원 여부는 미정이다.

### M3 구현 계획

[RF 목록](RF/README.md)의 제품 항목 32건에는 M3 10건이 포함된다. RF-026~032는 **완료**, RF-033~035는 예정이다. [독립 UDP 시험](Validation/RF-026/2026-12-21-udp.md)을 통과했다. [RF-027 1~4단계](Validation/RF-027/2026-12-21-emulator.md)와 [5단계 Docker 통합](Validation/RF-027/2026-12-21-docker.md)을 검증했다. [Device Profile Runtime의 1~4단계 시험](Validation/RF-028/2026-12-21-runtime.md)을 통과했다. [5단계 물리 시험](Validation/RF-028/2026-12-21-physical.md)에서 Windows Motion Server와 시험 전용 `eno1`을 직결해 3축·CPX 통신, 외부 실행부 단절·재연결 및 IPC 1·2·4 ms를 비교했다. 실제 경과 시간 기준 IPC 기본 주기를 2 ms로 확정했다. 외부 실행부 측 통신 모듈은 DTC 제공 Omniverse 범용 Extension에서 재사용한다. 각 작업의 범위와 합격 기준은 개별 문서에서 관리한다.

| 단계 | 작업 | 선행 RF | 주요 검증 |
| --- | --- | --- | --- |
| 1 | [RF-026](RF/RF-026-external-model-communication.md) 외부 동작 모델 UDP 통신 (완료) | 없음 | 양방향 기준 패킷, 세션·WD, 최신 전체 이미지 교환 |
| 1 | [RF-027](RF/RF-027-fmu-runtime-emulator.md) FMU Runtime Emulator (완료) | [RF-026](RF/RF-026-external-model-communication.md) | 실제 FMU의 2 ms Step과 UDP 입출력 재현 |
| 2 | [RF-028](RF/RF-028-device-profile-runtime.md) Device Profile Runtime (완료) | [RF-026](RF/RF-026-external-model-communication.md) | 단일 OD와 주기 단위 IPC, EtherCAT 비동기 응답 |
| 2 | [RF-029](RF/RF-029-cia402-drive-common-adapter.md) CiA 402 Drive 공통 어댑터 (완료) | [RF-027](RF/RF-027-fmu-runtime-emulator.md), [RF-028](RF/RF-028-device-profile-runtime.md) | 가상축 PP와 모드별 동작, B7 전이, 현재 상태에 따른 Homing 종료 |
| 2 | [RF-030](RF/RF-030-remote-io-common-adapter.md) Modular Remote I/O 공통 어댑터 | [RF-027](RF/RF-027-fmu-runtime-emulator.md), [RF-028](RF/RF-028-device-profile-runtime.md) | CPX 채널 바인딩, 실린더·아날로그 지연, OP 이탈 |
| 3 | [RF-031](RF/RF-031-simulation-time-manager.md) Simulation Time Manager | [RF-027](RF/RF-027-fmu-runtime-emulator.md), [RF-028](RF/RF-028-device-profile-runtime.md) | 모델 구성별 Benchmark, 공통 배율과 누적 Step 제어 |
| 3 | [RF-032](RF/RF-032-external-model-fault-recovery.md) 외부 모델 장애 처리 및 복구 (완료) | [RF-029](RF/RF-029-cia402-drive-common-adapter.md), [RF-030](RF/RF-030-remote-io-common-adapter.md), [RF-031](RF/RF-031-simulation-time-manager.md) | 단절·과부하·장치 장애 구분과 재개 조건 |
| 4 | [RF-033](RF/RF-033-m3-ethercat-integration.md) M3 EtherCAT 시스템 통합 검증 | [RF-026](RF/RF-026-external-model-communication.md)~[RF-032](RF/RF-032-external-model-fault-recovery.md) | Windows Master와 Edge-ubuntu 통합 및 Linux Master 재검증 |
| 4 | [RF-035](RF/RF-035-dtc-omniverse-extension.md) DTC 제공 Omniverse 범용 Extension | RF-026~032 | 동일 PC에서 UDP 계약, 공통 USD 신호 연결, 실행·장애 처리와 설치·재사용 검증 |
| 4 | [RF-034](RF/RF-034-omniverse-runtime-integration.md) Omniverse 실환경 연동 검증 | [RF-033](RF/RF-033-m3-ethercat-integration.md), [RF-035](RF/RF-035-dtc-omniverse-extension.md) | 실제 ovFMI·기구 모델 연동과 에뮬레이터 결과 대조 |

1. **통신과 시험 환경 구축** — RF-026은 모의 송수신으로 먼저 검증한다. RF-027은 Edge-ubuntu의 별도 컨테이너에서 동작 모델을 실행한다.
2. **DTC 구조 전환** — RF-027과 RF-028을 완료했다. RF-029의 1~2단계에서 [TD-010 Homing](TD/TD-010-f-kr-homing-statusword.md)과 [TD-009 Fault Reset](TD/TD-009-f-kr-fault-reset-rising-edge.md)을 완료했다. [3단계 연동 시험](Validation/RF-029/2026-12-21-drive-adapter.md)에서 Emulator의 v2 Wrapper와 DTC 공통 어댑터를 검증했다. [4단계 Docker 시험](Validation/RF-029/2026-12-21-docker-drive.md)에서 PP·PV 복귀와 즉시 재Homing을 확인했다. [5단계 Windows 물리 연동](Validation/RF-029/2026-12-22-physical.md)에서 PP·PV·Jog와 Homing 79건을 검증했다. 활성 Homing의 중복 요청은 공개 API에서 거부됐다. 모드 6을 유지하며 B4 해제 반영 전에 재요청하는 다른 Master와의 호환성은 후속 검토로 분리하고 RF-029를 완료했다. [RF-030](RF/RF-030-remote-io-common-adapter.md)의 [1~4단계 자동 시험](Validation/RF-030/2026-12-22-remote-io.md)에서 CPX 2대와 외부 FMU 4개의 신호 교환 및 OP 이탈·복귀를 검증했다. [5단계 물리 시험](Validation/RF-030/2026-12-22-physical.md)에서 Windows Motion Server와 IO Control Panel을 연결해 실린더별 21회 왕복, 아날로그 변경 16건과 26,499주기 WKC 9/9를 확인하고 RF-030을 완료했다.
3. **시간과 장애 관리** — [RF-031 1~4단계](Validation/RF-031/2026-12-22-time-gear.md)에서 DTC가 목표 Step을 계산해 직선축과 CPX 두 대에 공통 Time Gear를 적용했다. [5단계 물리 시험](Validation/RF-031/2026-12-22-physical.md)에서 Windows Motion Server를 통해 배율별 운전, 이동 중 변경, 재기동과 연산 지연 장애를 검증하고 RF-031을 완료했다. [RF-032 1~4단계](Validation/RF-032/2026-12-22-recovery.md)에서 유지 모델의 통신 복구, 지속 지연 시 운전 취소, 재생성 후 위치 수락을 검증했다. [5단계 물리 회선 시험](Validation/RF-032/2026-12-22-physical.md)에서 장애 6종과 복구 절차를 검증하고 총 41,440주기에서 WKC 9/9를 확인해 RF-032를 완료했다.
4. **Extension 개발 및 시스템 통합 검증** — RF-033의 에뮬레이터 시험과 RF-035 개발은 병행 가능하다. 대상 환경 확보 시 FMI 자료형·Wrapper 호환성을 먼저 확인할 수 있다. RF-034에서 RF-035 배포물을 사용해 실제 Omniverse 결과를 RF-033과 비교한다.

#### M3 단계별 검증 목표

| 이정표 | 확인할 결과 | 주관 RF |
| --- | --- | --- |
| M3.1 | DTC 통신 모듈과 FMU Runtime Emulator 간 세션 수립 및 첫 데이터 교환 | RF-026·027 |
| M3.2 | Windows Motion Server에서 실제 EtherCAT을 거쳐 외부 FMU 가상축 한 대의 PP 수락·도달 [확인 완료](Validation/RF-029/2026-12-22-physical.md) | RF-028·029 |
| M3.3 | 다축과 Remote I/O가 같은 Step의 결과를 반영 | RF-029·030 |
| M3.4 | Time Gearing, 장애 감지와 복구 검증 | RF-031·032 |
| M3.5 | 에뮬레이터 기반 전체 시스템 검증 | RF-033 |
| M3.6 | DTC 제공 범용 Extension으로 실제 Omniverse 환경에서 통합 검증 | RF-035·034 |

### DTC 프로세스 구성 — 설계 합의

M3 운영 구성에서 DTC와 Omniverse는 같은 PC에 배치하고 UDP Unicast를 유지한다. Omniverse에서 실행할 [범용 Extension](RF/RF-035-dtc-omniverse-extension.md)은 DTC가 공급한다. Omniverse 프로젝트의 작업은 설치·활성화, FMU 통합, USD 속성 및 기구 모델 연결에 집중한다.

- **EtherCAT Slave(C++)**는 EtherCAT 통신과 PDO 매핑을 담당한다. 외부 모델의 계산 완료를 기다리지 않는다.
- **Device Profile Runtime(Python)**은 장치별 단일 OD, 공통 어댑터, 파라미터 저장, 진단, Simulation Time Manager 및 Omniverse 통신을 담당한다. 기존 Functional Model Host의 FMU 실행 책임은 Omniverse로 이전한다.
- 두 프로세스는 같은 컨테이너에서 IPC로 연결한다. 현행 축별 요청과 I/O 요청을 동일 주기의 전체 입력 이미지로 묶고, 같은 Step의 피드백 전체를 일관되게 반영해야 한다.

[ADR-012](Design/ADR-012-external-model-interface.md)에 기동·운전·장애 복구의 공통 원칙을 반영했다. 내부 IPC 형식, 코드 배치, 클래스 구성과 계측·판정 수치는 해당 모듈을 구현할 때 구체화한다.

### CiA 402 Drive 공통 입출력 계약 — 설계 합의

[ADR-013](Design/ADR-013-drive-model-interface.md)에 따라 **PP·PV·Jog·가상 Homing**을 필수로 지원한다. 공통 입력 17개와 출력 4개를 사용한다. Controlword와 Statusword는 각각 UInt16으로 전달하며 동작 모델이 명령 해석, 상태 전이와 피드백 생성을 담당한다.

F-KR CMMT v2의 입력명 3개를 변경하고 [TD-009](TD/TD-009-f-kr-fault-reset-rising-edge.md)의 B7 상승 에지 판정을 반영해 직선축·회전축 FMU를 재빌드했다. 공통 어댑터의 변수명, 자료형, 물리 단위 및 OD 변환을 대조했다. F-KR CMMT의 비트 정의, 상태 전이, 명령 수락과 정지·재개 정책을 공통 규격으로 채택했다. 선택 기능별 지원 여부는 별도 확인이 필요하다.

모델별로 **그대로 제공 / Wrapper에서 보완 / 미지원 / 미확인**을 기록한다. 공개 OD 목록과 공통 모델 신호를 1:1로 가정하지 않는다. 예를 들어 저장 명령은 DTC가 처리하고 운동에 영향을 주는 파라미터의 적용은 모델과 확인한다. 다른 팀의 CMMT FMU는 실제 파일과 동작 시험을 받기 전까지 미확인으로 둔다.

### Remote I/O 공통 입출력 — 설계 합의

[ADR-012](Design/ADR-012-external-model-interface.md)에 따라 복동 실린더는 전진·후진 DO와 전진단·후진단 DI를, 아날로그 지연 모델은 Int16 AO·AI를 교환한다. 각 모델의 입력·출력은 각각 2바이트다. EtherCAT OP를 벗어난 station의 DO는 OFF, AO는 raw 0으로 전환하고 모델 계산은 계속한다. OP 복귀 후 새 유효 RxPDO부터 출력을 적용한다. UDP 세션 장애 시에는 기존 통신 복구 규칙을 따른다.

### Fault Reset 전이와 Homing 종료 — 설계 합의

[ADR-013](Design/ADR-013-drive-model-interface.md)에 따라 공통 어댑터는 관측한 Fault Reset 상승 에지에 대해 모델 입력 B7 ON·OFF를 각각 최소 100 ms 유지한다(초기값). Fault 해제까지 연장하거나 자동 재시도하지 않는다. Omniverse 실행부는 가속 또는 여러 Step 처리 중에도 B7 상승과 해제를 관측해야 한다.

[RF-029](RF/RF-029-cia402-drive-common-adapter.md)는 Motion Server TD-061과 연계한다. 최초 Homing과 재Homing 모두 Start 이후 유효한 Homing 모드 피드백의 B13=0·B12=1·B10=1로 정상 종료를 판단한다. B15는 참조 유효성을 나타낸다. DTC가 정상 운전 중 최신 유효 Statusword를 그대로 전달하므로 B15 지연·전이 보존이나 Omniverse의 별도 시간 보정이 필요 없다.

### 전체 가상장치의 주기 데이터 일괄 교환 — 설계 합의

[ADR-012](Design/ADR-012-external-model-interface.md)에 따라 `ACTIVE`에서는 [RF-028](RF/RF-028-device-profile-runtime.md)의 유효한 주기 IPC 요청마다 입력 이미지 한 건을 송신하고 최신 유효 출력으로 IPC에 응답한다. 별도 입력 송신 타이머를 두지 않는다. 건너뛴 회차와 개별 SDO 요청에는 입력을 송신하지 않는다. 새 결과가 없으면 직전 출력을 유지하면서 장기 미수신을 감시한다. DTC는 명령 큐와 이력 재생 없이 방향별로 하나의 Process Image를 관리한다. 모든 가상 Drive와 Remote I/O에 연결된 동작 모델을 인스턴스 단위로 묶어 동일 시점에 확보한 최신 입력 스냅샷과 동일 Simulation Step의 출력을 각각 일괄 교환한다. OD 변환과 채널 바인딩은 DTC가 담당한다. Omniverse는 EtherCAT 구성 정보 없이 인스턴스별 표준 신호를 교환한다.

양쪽은 축과 I/O 동작 모델을 통틀어 고유한 이름을 사전에 맞춘다. 양방향 모두 매 주기 인스턴스별로 이름 길이, 가변 길이 ASCII 이름(1~64바이트), 인터페이스 종류, 데이터 길이와 표준 신호를 함께 보낸다. 세션 동안 각 방향의 인스턴스 순서를 고정하고 초기화 때 확보한 버퍼와 검증된 데이터 오프셋을 재사용한다.

DTC와 Omniverse의 통신 모듈은 세션 내 배치가 고정된 바이너리 데이터를 UDP Unicast로 비동기 송수신한다. 주기 데이터는 재전송하지 않는다. 일곱 메시지 모두 **26바이트 공통 헤더(방안 A)**를 사용한다. 버전, 메시지 종류, Session ID, Sequence Number, 인스턴스 수, 페이로드 길이에 이어 오프셋 24에 UInt16 `watchdog_counter`를 둔다. WD는 페이로드 길이에서 제외한다. DTC가 생성한 Session ID를 양쪽이 공유하며 순번은 방향별로 독립 관리한다. Timestamp는 제외한다. 통신 WD와 방향별 순번을 구분한다.

주기 데이터의 다중 바이트 수치는 Little Endian으로 전송한다. [ADR-012](Design/ADR-012-external-model-interface.md)의 `interface_type`은 CiA 402 Drive에 `0x0001`, Double Acting Cylinder에 `0x0101`, Analog Delay에 `0x0201`을 할당한다.

[RF-026](RF/RF-026-external-model-communication.md)의 공통 실행 정보는 입력 8바이트, 출력 28바이트다. 실행부는 완료 Step·실행 시간과 함께 `simulation_id`, `simulation_status`, `simulation_error_code`를 반환한다. 통신 세션과 모델 실행 환경의 수명, WD와 계산 성공 여부를 구분한다. 모델 구성 변경은 DTC 내부에서 판단한다. 성능 측정·운전 초기화·시뮬레이션 실행 개시에는 `SIMULATION_CONTROL_REQ`와 `SIMULATION_CONTROL_RES`를 사용한다. 같은 작업의 요청·응답과 재시도에는 하나의 `transaction_id`를 유지한다. 신규 기동 시 초기화 완료와 READY를 확인한 뒤 명시적으로 `START`를 요청한다. DTC는 해당 완료 응답과 RUNNING 피드백을 모두 확인한 뒤 Simulation Clock을 진행한다. 목표 Step 증가만으로 실행을 시작하지 않는다. 제어 메시지와 주기 이미지가 방향별로 공유하는 `sequence_number`로 실행 전후의 입력과 피드백을 구분한다.

### DTC Time Gearing — 제어 방식 합의 · 구현 미착수

**우선 범위는 가상 동작 모델의 진행 배율 `g = Δt_sim / Δt_wall` 제어다.** 기준 속도(1배), 감속(0 < g < 1), 가속(g > 1)에서 요청 배율과 실제로 진행한 모델 시간을 대조한다. [ADR-012](Design/ADR-012-external-model-interface.md)에 따라 M3에서 DTC가 Simulation Clock의 목표를 정하고 Omniverse가 FMU·Wrapper·연결된 물리 계산을 그 목표까지 실행한다. DTC는 EtherCAT 주기·DC, 통신 Watchdog·Timeout, 운전 지령의 물리량을 배율에 따라 변경하지 않는다.

2026-12-21 기준 로컬 실행 경로에는 공통 배율 설정이 없다. [축 실행부](../src/functional_model/runtime/axis.py)는 PDO 처리 사이의 실제 경과 시간을 어댑터에 전달한다. [F-KR](../src/functional_model/cia402_drive/adapter/f_kr_cmmt.py)은 가변 간격을 사용하고 [Copley](../src/functional_model/cia402_drive/adapter/copley.py)는 경과 시간을 모아 고정 간격으로 계산한다. [Remote I/O](../src/functional_model/remote_io/runtime.py)는 8 ms 고정 스텝을 사용한다. [RF-022](RF/RF-022-f-kr-cmmt-fmu.md), [RF-013](RF/RF-013-virtual-io.md), [TD-002](TD/TD-002-io-fmu-time-drift.md)의 시간 처리와 회귀 근거를 참조한다.

**배율과 실행 횟수는 DTC에서 결정한다.** Orchestrator가 Motion Server를 거쳐 가상장치 한 곳에 SDO로 요청한다. 같은 DTC의 가상축·가상 Remote I/O 전체에서 요청 배율·적용 배율·상태를 공유한다. DTC는 로컬에 저장한 측정 당시 구성과 현재 장치 구성을 비교해 최초 측정과 구성 변경 시에만 Benchmark를 자동 요청한다. 외부 FMU·실행 PC 교체 등에 대비해 동일 구성의 수동 재실행도 지원한다. 외부 실행부가 측정 결과를 반환하면 DTC는 최대 지원 배율을 결정하고 운전 초기화를 요청한다. 시험 실적은 운전 실적과 분리한다. 같은 구성으로 재접속·재기동·모델 재생성 시 기존의 유효한 상한을 재사용하고 모델 상태와 시간 기준점을 재확인한다. 상한 초과 요청은 SDO Abort로 거부하고 기존 설정을 유지한다. 운전 배율은 명시적 요청으로만 변경한다. 지속적인 성능 미달은 공통 Model Execution Fault로 처리하고 자동 복구하지 않는다.

**Omniverse는 고정된 실행 환경이다.** M3의 가상축과 Remote I/O는 외부 Communication Step을 2 ms로 통일한다. DTC가 배율에 따라 누적 목표 Step을 계산하고 각 FMU가 내부 계산 주기를 관리한다. Omniverse는 USD 속성 매핑과 ovFMI 공개 API를 사용해 실행하고 완료 Step과 실행 시간을 반환한다. FMU 교체 시 Time Gearing 전용 신호를 요구하지 않는다. 세부 인터페이스와 검증 조건은 [ADR-012](Design/ADR-012-external-model-interface.md)를 따른다.

**FMU 호환성 확인 사항** (2026-12-21, Linux 보유본). [FMI 3.0.2](https://fmi-standard.org/docs/3.0.2/)의 통신 Step, FMU 내부 적분 간격, 현행 어댑터 호출 간격을 구분한다. F-KR 직선·회전축, 실린더 및 아날로그 지연 FMU는 가변 통신 Step 지원을 선언한다. 실린더의 기본 실험값은 2 ms이며 현재 [I/O 어댑터](../src/functional_model/remote_io/adapter/fmi.py)는 8 ms를 사용한다. Copley는 가변 통신 Step 지원 선언이 없고 [현행 정의](../src/functional_model/cia402_drive/model_definitions/copley_drive_sim/__init__.py)는 기본 실험값과 같은 2 ms를 사용한다. M3에서는 각 FMU가 공통 2 ms Step으로 정상 실행되는지, 동작과 계산 정확도가 유지되는지 검증한다.

### 통신 세션 초기화 및 재연결 — 설계 합의

[ADR-012](Design/ADR-012-external-model-interface.md)에 따라 DTC가 `SESSION_REQ`를 보내고 Omniverse가 `SESSION_ESTABLISHED` 또는 `SESSION_REJECTED`로 응답한다. 최초 연결·재연결 모두 Omniverse가 `MODEL_OUTPUTS`를 먼저 주기 송신한다. DTC는 `READY`에서 `MODEL_INPUTS` 송신을 보류하고 첫 유효 출력 전체와 장치 상태를 확인한 뒤 `ACTIVE`에서 입력 전송을 시작한다. Watchdog 만료 시 기존 세션을 무효화하고 새 Session ID로 자동 재연결한다. 통신 재연결과 FMU 재생성을 분리한다. 가상축은 사용자 조작으로 운전을 재개하며 Remote I/O는 통신 복구 후 최신 유효 출력을 즉시 적용한다.

DTC가 요청한 인스턴스 전체에 대해 이름, 인터페이스 종류와 입력·출력 길이가 일치해야 한다. Omniverse에만 있는 추가 모델은 검증 및 주기 교환 대상에서 제외한다. 요청에는 인스턴스 설명, 성공 응답에는 공통 헤더만, 거부 응답에는 사유 코드와 관련 이름을 담는다.

같은 ID와 구성의 요청에는 성공 응답만 재전송한다. 기존 세션을 유지하는 동안 같은 ID의 구성 변경은 거부하고 다른 ID에는 `SESSION_BUSY`를 반환한다. Omniverse는 종료된 ID를 10초간 보관해 해당 ID의 지연 요청을 폐기한다. 별도 세션 종료 메시지는 두지 않는다.

### 양방향 Watchdog과 장치별 복구 — 설계 합의

새 세션의 WD 초기값은 0이다. 세션 메시지와 첫 유효 입력 전 출력은 0을 사용한다. DTC는 첫 입력을 1로 시작해 입력 이미지 송신마다 WD를 한 번 진행시킨다. Omniverse는 마지막 유효 입력 WD에 1을 더한 값을 반환한다. 65535 다음은 0으로 순환한다. 새 입력 이미지가 없으면 반환 WD도 유지한다. 양쪽은 상대 WD가 진행하지 않은 실제 경과 시간을 감시하며 만료 시 세션을 무효화하고 주기 송신을 중단한다. 모델의 명령 수락은 장치 피드백으로 확인한다. 정상 교환 중 감시 기준은 Time Gear와 무관하게 양쪽 모두 500 ms다. DTC는 첫 입력 송신 시 반환 WD 감시를 시작한다. Omniverse는 첫 유효 입력 수신 시 입력 WD 감시를 시작한다.

모델 통신 장애 시 EtherCAT 응답을 유지하고 세션의 가상축에 Fault를 합성한다. 새 세션의 최초 유효 피드백을 확인한 뒤에도 가상축은 새 Fault Reset·Enable·새 명령을 기다린다. Remote I/O는 장애 중 DI·AI를 유지하고 DO·AO를 계속 수신한다. 복구 후에는 새 출력 변경이나 별도 Reset 없이 최신 유효 DO·AO를 적용한다. Omniverse 실행부는 기존 운전 취소와 자동 재개 차단을 보장한다. 개별 장치 Fault는 해당 장치에 한정한다. 공통 Step 완료 불가 또는 지속적인 성능 미달은 전체 Model Execution Fault로 처리하며 통신 복구만으로 해제하지 않는다. 상세 조건은 [ADR-012](Design/ADR-012-external-model-interface.md)를 따른다.

### 통신 Timeout과 재시도 — 설계 합의

[ADR-012](Design/ADR-012-external-model-interface.md)의 초기 기본값은 세션 수립 요청 재시도·재연결 간격 1,000 ms, 양측 최초 데이터 대기 5,000 ms, 정상 통신 Watchdog 500 ms다. Omniverse는 `SESSION_ESTABLISHED` 최초 송신부터 첫 유효 입력을 기다리고 DTC는 해당 응답 최초 수락부터 첫 유효 출력을 기다린다. 같은 세션의 재시도로 대기 시간을 연장하지 않는다. 최초 입력 대기 만료 시 Omniverse는 세션을 해제한다. DTC는 응답 누락·Timeout·SESSION_BUSY를 횟수 제한 없이 재시도하며 구성 불일치는 수정 후 재기동한다.

### M3 시험 환경과 호환성 검토 — 구현 전

**Motion Server는 Windows에서 먼저 검증한 후 Linux로 이전한다.** DTC는 Linux에서 실행한다. 양쪽 시험에서 가상장치 구성과 FMU, 비교할 시나리오를 맞춘다. **M3 시험용 DTC와 FMU Runtime Emulator는 Edge-ubuntu에서 별도 Docker 컨테이너로 함께 실행한다.** Windows 개발 노트북에는 Motion Server와 제어 패널을 둔다. 기존 DT Demo와 시험용 EtherCAT 라인을 분리한다.

```text
Windows 개발 노트북                      Edge-ubuntu
제어 패널 → Motion Server ── EtherCAT ── eno1 → DTC M3
                                                ↕ 로컬 UDP
                                         FMU Runtime Emulator
                                         FMPy · Linux x86-64 FMU

기존 DT Demo EtherCAT ───────────────── enp1s0 → 운영 Soft ESC v1.0
```

시험용 에뮬레이터는 Omniverse의 모델 통신 상대 역할을 맡는다. Device Profile Runtime은 동일한 M3 UDP 계약으로 세션, Watchdog, 입출력 이미지, 목표·완료 Step과 실행 시간을 교환한다. 공통 배율과 시간 제어는 DTC에 유지한다. 에뮬레이터는 FMPy로 기존 Linux용 FMU를 2 ms 간격으로 실행한다. 시험용 UDP는 호스트 내부에서 처리하며 추가 물리 NIC가 필요 없다. 두 컨테이너가 host 네트워크를 쓰는 경우 루프백에 시험 전용 UDP 포트를 바인딩하는 방안을 우선 검토한다.

이 구성은 개발·회귀 시험용이다. 실제 Omniverse의 ovFMI 자료형 호환성, USD 매핑, PhysX 연동과 렌더링 부하를 포함한 최대 배율은 대상 환경에서 별도 검증한다. 에뮬레이터에서 측정한 Benchmark 상한은 Omniverse에 재사용하지 않는다. DTC와 Omniverse를 함께 실행할 PC의 구체적인 사양과 OS·버전은 후속 확정한다.

| Edge-ubuntu 포트 | 용도 | 적용 범위 |
| --- | --- | --- |
| `enp1s0` | 기존 DT Demo EtherCAT | 운영 Soft ESC와 현재 설정 유지 |
| `eno1` | M3 시험 전용 EtherCAT | 시험 컨테이너에서만 `KICKCAT_INTERFACE=eno1` 사용. 1차 시험은 Windows Motion Server의 전용 NIC와 직결 |
| `enx00e04c5347b8` | 관리 LAN (`192.168.5.92/24`) | SSH와 Omniverse 통신 경로. EtherCAT 시험에서 제외 |

시험 전에 Windows 전용 NIC와 `eno1`의 실제 배선을 확인한다. 양쪽 링크가 올라와 있어도 직결 여부는 따로 확인한다. 포트 분리 후에도 CPU와 메모리를 공유하므로 동시 시험 전후의 운영 통신 상태와 주기 지연을 비교한다.

- **운영 환경 분리** — DT Demo를 유지하는 동안 시험용 Master와 Slave는 운영 EtherCAT 라인을 공유하지 않는다. 별도 이미지 태그, Compose 프로젝트, 컨테이너 이름, 설정·저장 경로, 모델 통신 대상과 UDP 포트를 구분한다. 기존 Compose는 host 네트워크를 사용하므로 이미지 분리만으로 물리 포트와 호스트 자원이 분리되지 않는다.
- **ovFMI 사전 검증** — Linux 보유본의 `modelDescription.xml`과 바이너리를 대조했다. F-KR 두 축과 Copley에는 정수형 신호, 실린더에는 Boolean, 아날로그 지연에는 Int16이 있다. [ovFMI 0.3.3 Native Backend](https://github.com/NVIDIA-Omniverse/ovfmi/blob/main/docs/native-runtime-poc.md)의 FMI 3 스칼라 Float64 경로로는 이 신호들을 직접 전달할 수 없다. 대상 런타임과 Wrapper에서 자료형·부호·비트 보존을 먼저 입증한다. 공통 EtherCAT·UDP 계약은 유지한다.
- **바이너리** — 현재 F-KR 직선·회전축, Copley 및 아날로그 지연 FMU는 Linux x86-64 바이너리만 포함한다. 실린더에는 Windows와 Linux x86-64 바이너리가 모두 있다. FMU는 Omniverse 실행 호스트의 OS와 맞춘다. Motion Server의 Windows → Linux 이전과 구분한다.
- **리뷰 후 회귀 항목** — 단방향 단절 후 PP 자동 재개 차단, 중간 상태가 없는 재Homing과 지연된 Start 구분, 개별 축 Fault와 공통 Step 실패의 구분, 동일 구성 재기동 시 측정 결과 재사용, 구성 변경 시 자동 재측정 및 동일 구성의 수동 재실행을 확인한다. DT Only / Sync별 허용 배율은 Orchestrator가 관리한다.

### 후속 검토와 검증 순서

Edge-ubuntu의 에뮬레이터로 단일 축부터 UDP·EtherCAT 통합, 장애 복구, Time Gearing을 검증한다. 아래 실제 Omniverse 관련 검증은 대상 환경에서 별도로 진행한다. 에뮬레이터 시험과 실제 Omniverse 시험의 결과를 구분해 기록한다.

1. F-KR CMMT와 CopleyDriveSim의 변수·동작을 대조한다. 대상 FMU의 FMI 방식, 바이너리, Wrapper 배포 조건 및 ovFMI·Kit/Isaac Sim 호환성을 확인한다. 특히 [ovFMI 0.3.3 Native Backend](https://github.com/NVIDIA-Omniverse/ovfmi/blob/main/docs/native-runtime-poc.md)의 FMI 3 스칼라 Float64 제약과 F-KR의 UInt16, Int8, Int16 신호 경로를 대조한다.
2. 단일 축에서 FMU와 PhysX가 위치·속도·외력 중 무엇을 계산하는지 정한다. 입력 적용, Step, 피드백 반환 순서와 Reset 동작을 확인한다.
3. 세션 경합과 종료된 ID의 10초 보관·폐기 동작을 검증한다. 크기 초과 시 분할·재조립 규칙을 정한다. 새 외부 모델 설정 키가 기존 Remote I/O의 폐기 설정 검사에 걸리지 않도록 검증한다. 요청·재연결 간격, 최초 출력 대기와 Watchdog의 경계값, 거부 사유별 재시도 여부를 시험한다. 양쪽의 Little Endian 인코딩·디코딩, 인터페이스 코드, 공통 헤더의 오프셋, 블록 수와 길이, 양방향 독립 순번 처리를 검증한다. 이름 길이 경계, 중복, 인터페이스·길이 불일치, 세션 중 순서 변경 및 새 세션에서의 오프셋 재계산을 검증한다. 추가 모델 허용, 요청 모델 누락 시 전체 거부, 양쪽 기동 순서, 구성 거부, 요청·응답 유실과 중복, 첫 유효 피드백 전 입력 미송신, 최초 출력 유실 후 다음 유효 출력 수락, Watchdog 만료, 각 프로그램 재시작 및 이전 세션 데이터 거부를 검증한다. 기존 표시용 UDP/JSON과 M3 모델의 바이너리 주기 데이터를 구분한다.
4. 실제 EtherCAT 경로에서 단일 가상축 PP의 수락·도달·Stop·Fault 및 재초기화를 먼저 확인한다. PV·Jog·가상 Homing도 각 모드의 지령과 피드백을 검증한다. 다음 주기 반영, 연속 응답 누락 시 출력 유지, 최신 상태로의 갱신, B7 유지 중 재요청, B7 해제 후 준비 전이를 검증한다. 재Homing은 중간 출력 없이도 정상 종료 후 이전 모드로 복원하고, 이전 완료값으로 조기 복원하지 않는지 확인한다. 모델 지연·단절 중 WKC 유지, 축 Fault 및 B10·B12 해제, 장애 중 Reset 거부, 복구 후 축 자동 재개 방지를 확인한다. DI·AI 유지, DO·AO 변경·미변경 양쪽의 즉시 적용, CPX 기본 진단 유지와 늦은 패킷 폐기도 검증한다.
5. 가상축에서 Time Gear를 쓰고 가상 CPX에서 읽는 경우와 반대 방향에서 공통 요청·적용 상태가 일치하는지 검증한다. 실제 장치에 전용 SDO를 쓰지 않고 감속·기준·가속에서 고정 Step 유지, 잔여 시간 이월과 중복·누락 목표 처리를 검증한다. Benchmark 후 첫 상태를 동일 설정의 신규 기동과 비교한다. 상한 초과 시 SDO 거부와 기존 설정 유지, 누적 완료 Step·실행 시간의 구간 차이, 일시 지연과 지속 과부하의 구분, Fault 후 자동 재개 방지, EtherCAT·WD 시간 독립성을 확인한다. 공정 대기·Timeout의 시계는 상위 애플리케이션에서 별도 결정한다.
6. Remote I/O의 신호 형식과 기존 채널 바인딩, station별 OP 이탈·복귀를 검증하고 기존 로컬 호출 간격 8 ms에서 M3의 2 ms Step으로 변경할 때 실린더 센서 전환과 아날로그 지연 시간을 시뮬레이션 시간 기준으로 비교한다. 다축·Remote I/O 혼합 구성에서 같은 시점의 데이터 적용, 분할 패킷 누락 시 전체 이미지 유지, 최신 이미지로의 일괄 갱신과 장치 Fault의 개별 처리 및 공통 Step 실패 시 전체 출력의 일관성을 검증한다.

근거는 [DT Demo 구현 계획](https://github.com/IlgonKo/DT-demo/blob/main/docs/planning/orchestrator-implementation-plan.md) v0.23 §9, [시스템 사양](https://github.com/IlgonKo/DT-demo/blob/main/docs/specifications/DT_Demo_System_Specification.md) §4·§16 및 2026-12-18 Soft ESC 설계 합의다. 위 목록은 검증 항목을 주제별로 묶은 것이다. 선행 관계는 상단 M3 구현 계획을 따른다.

## 후속 논의 — Simulation Time Manager (가칭)

**독립 모듈 확장은 검토 보류 / 2026-12-21 인계.** 이번 [RF-031](RF/RF-031-simulation-time-manager.md)은 Device Profile Runtime 내부의 M3 Time Gearing에 한정한다. 독립 모듈의 설계·구현, 별도 저장소 개설과 아래 확장 기능은 이번 작업 범위에 포함하지 않는다. M3에서 확인한 실행 제약과 계측 결과를 토대로 분리 여부를 검토한다.

### 목적과 시간 영역

FMU, Omniverse, 가상 센서 등 여러 Digital Twin 구성 요소에서 공통 시간 관리 기능을 재사용하는 방안을 검토한다. 장시간 공정의 특정 구간 재실행, 장애 직전 상태 복원, 동일한 초기 상태에서 여러 Recipe와 산업용 AI 제어 전략을 비교하는 실험을 지원하는 것이 장기 목표다.

- **Control Time**은 실제 컨트롤러와 EtherCAT 통신 주기, Distributed Clock(DC), Watchdog 및 통신 Timeout에 사용하는 시간 영역이다. 시뮬레이션 배율·정지·복원으로 이 영역을 조작하지 않는다.
- **Simulation Time**은 동작 모델과 연결된 가상 구성 요소가 공유할 시간 영역이다. 실시간 컨트롤러와 공정 대기가 남아 있으면 모델을 가속해도 전체 Recipe의 실행 시간은 같은 비율로 줄지 않을 수 있다.

### 검토 순서 초안

| 단계 | 논의할 기능과 경계 |
| --- | --- |
| 1 | DTC에서 검증한 Time Gearing의 분리 가능성, M3에서 DTC가 관리하는 Simulation Clock 목표를 다른 구성 요소에도 제공할 때의 경계와 인터페이스를 검토한다. 초기 후보는 독립 라이브러리다. 프로세스·저장소 분리 시점은 미정이다. |
| 2 | Pause / Resume, 지정 간격의 Single Stepping, 모델 상태를 보존하고 시간 기준점을 바꾸는 Time Rebasing을 검토한다. ‘기준시간 이전’의 정확한 의미는 별도로 확인한다. |
| 3 | Checkpoint / Restore와 특정 시뮬레이션 시점으로 이동하는 Time Jumping을 검토한다. 단순 기준점 변경과 구분하고 이동할 시점의 상태를 일관되게 확보하는 방법을 정한다. |
| 4 | 복수 FMU·Omniverse·가상 센서의 동기화와 시나리오 분기를 검토한다. 예를 들어 동일한 Checkpoint A를 매번 복원한 뒤 Recipe A/B/C를 각각 실행해 결과를 비교한다. |

재논의 시 [FMI 3.0.2 사양](https://fmi-standard.org/docs/3.0.2/)과 대상 FMU별 상태 저장·복원 지원 여부를 확인한다. DTC, 프로파일 어댑터, FMU, 가상 I/O, Sequencer와 Controller의 상태를 어디까지 함께 복원할지 정한다. 실장비가 연결된 환경의 시간 조작 제한, 가속 시 연산 성능과 통신 주기의 관계, 기존 DT Demo 일정과 연동 방식에 미치는 영향도 검토한다.

## v1.0 구현 현황 — 2026-12-18

Soft ESC는 FMU/기타 동작 모델을 EtherCAT 장치 프로파일에 연결하는 독립 패키지다. CiA402 Drive와 EtherCAT Modular Device Profile 기반 Remote I/O를 제품 범위로 한다. [ADR-001](Design/ADR-001-system-architecture.md), [ADR-009](Design/ADR-009-product-scope-and-boundaries.md)을 따른다.

2026-12-18 당시 제품 RF 22개 중 **완료 16 / 진행 중 0 / 보류 6 / 예정 0**이다. RF-006~009는 외부 구상 참고 이력 4개이며 제품 미완료 목록에 포함하지 않는다. 개별 판정과 근거는 [RF 목록](RF/README.md)을 우선한다.

| 영역 | 현재 근거와 범위 |
| --- | --- |
| EtherCAT·SDO/PDO·혼합 버스 | RF-001~005/002-1 완료. 기존 통신 기반 재사용 |
| 구성·파라미터·동적 PDO | RF-010/011/014 완료. 독립 .env, 축 이름 기반 영구 저장, PRE-OP 축 재매핑 |
| 축 프로파일·동작·FMU | RF-015/016/017/022 완료. F-KR 직선/회전 FMU, Copley는 기존 지원 범위 |
| Modular Remote I/O | RF-013 완료. CPX-AP-I DI/DO/AI/AO, 모듈 구성 기반 고정 PDO·매핑 읽기, 최소 SDO |
| IO 어댑터·동작 모델 | 실린더/아날로그 지연 FMU·binding·고정 8ms 계산 및 혼합 통신 검증 완료. 실린더는 DO/DI만 연결 |
| 진단·장애 격리 | RF-018 및 RF-013/022 회귀 완료. 모델 Host 장애 중 Slave 유지, 수동 Docker 복구 |
| 독립 배포 | RF-012 보류. 현재 벤치 Docker·축+IO·저장/복구 완료, 새 PC/OS와 최종 Demo 배치는 추후 장비 설정 시 함께 확인 |

RF-015 세부 한계·중복 명령·Fault 중 취소는 자동 시험 근거로 인정하여 추가 물리 반복 없이 완료했다. RF-022의 6,446 tick 비교 및 직선/회전·혼합 물리 시험은 FMU 전환 회귀 근거다. 모든 명령 조합의 물리 전수 시험이나 RT 성능 보증은 아니다.

## v1.0 릴리즈 이후 작업 방침

현재 구현은 [Soft ESC v1.0.0](Releases/v1.0.0.md)으로 릴리즈한다. [ADR-011](Design/ADR-011-v1-maintenance-policy.md)에 따라 **DT Demo 완료 전 추가 기능 RF를 구현하지 않는다.** 버그 및 이미 구현된 기능의 미비점은 TD로 추적·보완하고 영향 범위 회귀 후 필요 시 1.0.x 패치로 제공한다.

| 시점 / 분류 | 작업 | 현재 처리 |
| --- | --- | --- |
| Demo 전 유지보수 | TD: 버그·기구현 기능 미비점 | 재현/근거 확인 → 기존 계약 내 수정 → 회귀. 기능 확대를 TD로 우회하지 않음 |
| Demo 장비 설정 시 | RF-012: 최종 3직선축·CPX/Loader 설정 및 새 Edge 배포 확인 | 보류 유지. 장비 구성 때 한 번에 진행하며 기존 검증 재사용 |
| Demo 완료 후 | RF-021: 실린더 정격 유량 설정 노출 | 보류. 현재 실린더 FMU 유지 |
| v1.0/Demo 범위 외 | RF-019/020: 파라미터 관리 API·변경 이력 | 장기 구상만 보존, 현재 구현 대상 아님 |

v1.0에서 합의한 Demo 핵심 장치 기능의 필수 구현은 완료했다. 외부 통합에서 Soft ESC 기존 계약의 결함이 확인되면 TD로 대응한다. Demo 완료 뒤 신규 RF의 범위·순서를 사용자와 다시 정하며 자동 재개하지 않는다. 자세한 Demo 요구 대조는 [분석 자료](DT-demo-gap-analysis.md)를 따른다.

## v1.0의 외부 시스템과의 책임 경계

| Demo 요구 | Soft ESC 제공 기능 | 외부 책임 |
| --- | --- | --- |
| X1/Y/Z 운전 | F-KR 직선 FMU의 PP/PV/Jog/Homing/Stop·피드백 | Orchestrator 명령 분배·Sequence·축 Pairing |
| Loader | DO→실린더 FMU→양단 DI | 공정 순서·Timeout·인터록·완료 판단 |
| State Alignment | 일반 PP/IO 명령과 상태 피드백 | 실제 상태 읽기·정렬 순서·허용오차·실제 장비 이동 판단 |
| Parameter Pairing | 지원 SDO read/write/readback·저장, PRE-OP 축 매핑 | 실제↔가상 비교·선택 적용·상태 전환 및 Master 프로세스 이미지 재구성 |
| DT 표시 | EtherCAT 장치 피드백 | Orchestrator→ROS2/Omniverse 전달·표시·충돌 처리 |

Motion Server 소스/.env는 Soft ESC 실행 의존성이 아니다. Soft ESC에 별도 DT 모드 라우터·ROS2 Bridge·모델 위치 덮어쓰기 API를 추가하지 않는다. 외부 연동 시험에서 Soft ESC의 계약 위반이 확인되면 해당 결함만 제품 작업으로 분리한다.

## 유지하는 제한과 후속

- Demo 기본 축은 F-KR FMU를 사용한다. Copley는 기존 PP/Reset 등의 범위를 유지하고 Moving B8/Halt 차이를 지원 완료로 간주하지 않는다.
- CPX는 고정 PDO와 mapping/assignment 읽기만 지원한다. IO-Link, 진단 PDO·이력·Emergency는 제외한다. 모델 오류는 내부 진단이며 CPX 오류로 전달하지 않는다.
- 아날로그 FMU 오프라인 시험은 완료했고 사용자 결정으로 수동/물리 FMU 전체 왕복은 생략했다. 이를 미완료 Demo 필수 작업으로 다시 넣지 않는다.
- 회전 modulo·최단 경로, CSP 확장·보간, 실제 힘/토크 모델과 RT 보증은 이번 완료 범위 밖이다.
- NIC 추가 시험은 보류, 동일 Edge Master/Simulator 배치는 장기 옵션이다.
- 외부 관리 경로의 모델 재초기화는 장기 후보이며 현재 장애 복구는 Docker 재시작이다. RF-019에 자동 포함하지 않는다.
- TD-001의 오래된 상태 표기와 후속 Abort 검증 근거 대조는 문서 정합성 후속이다. 이미 구현된 응답 보정을 미구현이라고 다시 판단하지 않으며 전체 TD 완료는 별도 근거 대조 후 결정한다.

## v1.0 문서와 설정

장치/버스는 독립 .env, 모델 특성은 model_presets JSON, IO 인스턴스 운전·초기 조건은 IO_MODEL_INSTANCES를 사용한다. 축 파라미터와 PDO 매핑 파일은 책임을 분리해 저장한다. CPX 매핑은 모듈 구성에서 생성하며 별도 저장하지 않는다.

ADR은 채택한 결정, RF는 범위·상태·완료 기준, Validation은 시험 조건/결과/한계, Work_log는 날짜별 이력을 보관한다. 과거 계획의 미구현 표시는 현재 상태가 아니다. RF-022 코드·소스·시험·보고서와 이번 RF-015 완료 정리를 함께 버전 관리하며 생성 FMU/로그·운영 .env/state는 기존 보관 정책을 유지한다.

## 날짜별 초기 계획 이력 — 현행 계약 아님

아래 9~10월 JSON/native·미완료 설명 및 선택 리드백·내부 상태 초기화 초안은 당시 기록이다. v1.0은 기존 ADR과 RF 최신 절을, M3 목표 구조는 ADR-012를 우선하며 완료된 작업을 다시 미완료로 해석하지 않는다.

정리 기준: 2026-09-15

상태: KickCAT 기본 타당성 검증(RF-001~004 및 RF-002-1)을 완료하고 Omniverse DT 연동 설계를 합의했다. 혼합 버스·라우터·모드 전환·DT 연동은 RF-005~008의 신규 계획이며 미검증이다. TD-001, 실제 Fault 주입·복구와 성능 검증은 계속 후속 범위다.

## 1. 목적

실제 CMMT 드라이브 없이도 우리가 개발 중인 Motion Server의 PySOEM 경로를 실제 EtherCAT 프레임으로 검증하는 소프트웨어 장치 시뮬레이터를 만든다.

- 첫 대상은 CMMT이며, 기존 OD Model과 CiA 402 가상 장치 모듈을 재사용한다.
- 소프트웨어 ESC 및 EtherCAT 슬레이브 통신 계층은 외부 구현을 활용한다.
- 장치의 명령 의미, 상태 전이 및 모션 동작은 우리가 만든 모듈이 담당한다.
- 별도 저장소와 실행 패키지로 구성한다. 다른 장치로 확장할 수 있는 이름을 사용하지만, 추가 장치 구현을 현재 범위에 포함하지 않는다.

저장소: https://github.com/IlgonKo/ethercat-device-simulator

Windows 로컬 경로: `C:\Users\Festo\Documents\ethercat-device-simulator`

기존 Motion Server 저장소의 현재 Windows 로컬 경로: `C:\Users\Festo\Documents\motion-server`

## 2. 합의한 방향

| 항목 | 합의 내용 |
| --- | --- |
| 마스터 | 기존 PySOEMMaster를 유지한다. KickCAT 마스터로 교체하지 않는다. |
| 통신 | 실제 NIC와 EtherCAT 케이블을 통해 마스터와 시뮬레이터를 연결한다. |
| 시뮬레이션 엔진 | KickCAT으로 진행한다. acontis 검토는 보류하며, 기본 빌드·PDO 및 정상 SDO 경로는 검증했고, Abort 호환성은 TD-001로 보류한다. |
| 장치 동작 | 기존 OD·CiA 402 모듈을 기본 경로로 유지한다. 2026-10-26 결정으로 별도 Model Host에서 Co-Simulation FMU를 대체 모델로 연결하는 방향을 채택했다. ADR-003 참조. |
| 최종 마스터 구성 | 충분한 검증 후 PySOEMMaster 하나로 통일하는 것을 목표로 한다. |
| 전환 기간 | MockMaster를 유지해 개발과 회귀 테스트에 사용한다. 지금 제거하거나 축소하지 않는다. |
| 운영체제 | Windows PC가 Motion Server/PySOEM 마스터 역할을 하고, 별도 Linux PC에서 KickCAT 시뮬레이터를 실행한다. |

## 3. 타당성 검증 벤치 구성 (RF-001~004)

```text
Windows PC                         별도 Linux PC
Axis Control Panel                 KickCAT Simulator
        ↕ TCP                              ↕
Motion Server / PySOEMMaster        소프트웨어 ESC·슬레이브 스택
        ↕                                  ↕
EtherCAT 전용 NIC ── 실제 케이블 ── EtherCAT 전용 NIC
                                           │
                                    장치 연결 어댑터
                                           │
                                VirtualOdBridge ↔ OD Model
                                                   ↕
                                         VirtualCiA402Servo
```

- 각 PC에 EtherCAT용 NIC 하나씩을 사용해 물리 케이블로 직결한다.
- 인터넷, GitHub 및 SSH 접속은 Wi-Fi 또는 별도 관리용 인터페이스로 분리한다.
- Windows PySOEM의 NIC 접근 환경과 Linux 시뮬레이터의 NIC 접근 권한을 검증 준비 시 확인한다.
- Windows PC 내부의 네이티브/VM 실행 방식은 실제 Master 실행 환경을 확인해 기록한다. 이전 Hyper-V Docker 설정을 이번 구성에 자동 적용하지 않는다.
- 한 VM 안의 veth 구성은 현재 테스트 벤치 기준이 아니다.
- 초기에는 기능 검증을 수행하고, 목표 CSP 주기의 성능 검증은 후속 단계로 구분한다.

## 4. 모듈 책임과 연결 경계

### 외부 통신 계층

KickCAT의 소프트웨어 ESC 및 슬레이브 스택이 EtherCAT 프레임, ESC 레지스터, SII/EEPROM, SyncManager, FMMU, EtherCAT 상태 전이 및 CoE 메일박스 처리를 담당하는 방향이다.

KickCAT의 `LAN9252 (SPI), XMC4800` 지원 표기는 실제 장치용 ESC 하드웨어 지원 목록이다. 이번 소프트웨어 시뮬레이션은 `EmulatedESC`를 사용하므로 해당 칩을 필요로 하는 구성이 아니다.

### 기존 장치 계층

기존 Motion Server의 `docs/tasks/td/TD-029-virtual-od-bridge-pdo-sdo-routing.md`에서 확인한 책임 경계를 재사용 기준으로 삼는다.

- `PDO_Configuration`: PDO mapping의 index, sub-index, 순서 및 타입 정의.
- `VirtualOdBridge`: SDO read/write와 raw PDO payload를 OD Model에 연결.
- `OD Model`: 장치 값의 기준 저장소.
- `VirtualCiA402Servo`: `Model_Update` 시점에 OD를 읽고 장치 명령, 상태 전이, 시간 진행 및 모션 동작을 계산한 뒤 OD에 결과 기록.

의도하는 데이터 흐름:

```text
SDO 요청 → 메일박스 처리 → 어댑터 → VirtualOdBridge → OD
SDO 응답 ← 메일박스 처리 ← 어댑터 ← 값 또는 오류

raw RxPDO → VirtualOdBridge → OD
                                  ↓ Model_Update
                           VirtualCiA402Servo
                                  ↓
raw TxPDO ← VirtualOdBridge ← OD
```

### 타당성 검증 당시 검토 항목 (현재 결과는 RF-003/004 참조)

- KickCAT 내부 OD 저장소와 우리 OD의 연결 방식. 장치 값이 서로 독립적으로 변경되는 이중 기준을 만들지 않는다.
- SDO 접근 권한, 타입·길이 오류 및 Abort의 반환 방법.
- PDO assignment/mapping의 SDO 설정과 실제 process image 반영 방법.
- C++ 통신 계층과 기존 Python 모듈의 결합 방식 및 실행 프로세스 구성.
- 프레임 수신, PDO 반영, 모델 갱신, TxPDO 제공의 정확한 순서.
- 모델 시간의 기준과 `Model_Update` 호출 주기. 모든 수신 프레임을 모션 주기 하나로 취급하지 않는다.

기존 장치 모듈을 두 저장소에 단순 복제하지 않고 공통 패키지로 재사용하는 방안을 제안했다. 패키지 분리 위치와 의존성 구조는 아직 확정하지 않았다.

## 5. 후보 조사 결과

| 후보 | 확인한 사항 | 현재 판단 |
| --- | --- | --- |
| acontis EC-Simulator | 소프트웨어 네트워크·슬레이브 모사, 물리 NIC 기반 HiL 및 장치 통합 API 제공 | 2026-09-14 합의로 검토 보류. 현재 진행 대상에서 제외. |
| KickCAT | 소프트웨어 ESC·네트워크, 실제 NIC 및 Linux 가상 Ethernet 연결 문서, 프레임 송수신 및 장치 동작 호출 코드 확인 | 우선 검증 대상. 완제품 대체 가능성은 아직 미확인. |
| Beckhoff TE1111 | TwinCAT 환경에서 EtherCAT 네트워크 시뮬레이션 | 별도 패키지 구성과 런타임 의존성 때문에 후순위. |
| IBV icECAT Network Simulator | ENI, ESC RAM, PDO 및 SDO 콜백 제공. 공개 구성은 자사 마스터 Link Layer에 연결하는 SiL 라이브러리 | 외부 PySOEM 프레임을 처리하는 독립 실행 방식 미확인. |
| sid2baker/ethercat Simulator | Elixir 기반 Raw Ethernet 시뮬레이션, 상태·PDO·CoE 모사 | 추가 실행 환경과 통합 부담, 단순화된 DC 및 프로젝트 성숙도를 고려해 후순위. |
| ISG-virtuos | 실제 필드버스 연결도 제공하는 기계 시뮬레이션 플랫폼 | 독립적인 소프트웨어 ESC 엔진으로 사용할 근거를 확인하지 못해 직접 후보에서 제외. |
| SOES | ESC 접근 HAL을 갖는 슬레이브 스택 | 자체 소프트웨어 ESC 에뮬레이터는 아니므로 단독 대체품에서 제외. |
| IgH FakeEtherCAT | 마스터 API 대체 및 공유 메모리 기반 process data 모사 | PySOEM의 실제 프레임 경로 검증 조건과 다름. |
| OPAL-RT EtherCAT Slave | Hilscher 전용 통신 카드 사용 | 소프트웨어 ESC 기반 패키지 조건과 다름. |

acontis의 케이블 없는 SiL 구성은 EC-Master에 직접 연결하는 방식으로 설명돼 있다. 이를 PySOEM에 그대로 적용할 수 있다고 가정하지 않는다.

## 6. KickCAT 확인 사항과 제한

조사 시 확인한 upstream revision: `43ad3e9ce390f0f6d9548118098bcaafc0d4f1f1` (2026-08-05). Linux 저장소의 submodule은 이 revision으로 고정했으며 RF-001에서 빌드·실행을 검증했다.

- Windows 빌드 문서는 CMake, Conan, Windows GCC(w64devkit), Npcap 드라이버 및 SDK를 안내한다.
- Windows Ethernet 송수신 구현이 존재한다. 현재 시뮬레이터 전체의 Windows 빌드 성공은 아직 확인하지 않았다.
- Windows 지원 범위는 도구·테스트이며 실시간 동작을 보장하지 않는다.
- 에뮬레이터에는 DC 시계, 드리프트 및 SYNC0 모델이 있으나, 우리 PySOEM/DC/CSP 요구를 충족하는지는 별도 검증한다.
- 기능표는 방향별 복수 PDO SyncManager를 지원하지 않는다고 명시한다. 대상 CMMT 설정과 비교해야 한다.
- 기본 `network_simulator`는 수신 프레임 처리 후 슬레이브 루틴 및 장치 `step()`을 호출한다. 우리 모델 갱신 순서를 맞추는 어댑터 검토가 필요하다.
- 라이선스는 CeCILL-C이다. 실제 배포 시 포함 코드·수정분·의존성의 배포 조건을 반영한다.
- 자체 마스터 예제의 성공이나 실제 ESC 하드웨어에 대한 검증 이력을 PySOEM과 소프트웨어 시뮬레이터의 검증 완료로 해석하지 않는다.

## 7. 단계별 진행 계획

각 단계의 실행·검증 기록은 [RF 목록](RF/README.md), 미해결 보류 항목은 [TD 목록](TD/README.md), 작업 이력은 [작업 일지](Work_log.md)에서 관리한다.

| 단계 | 작업 | 완료 기준 | 상태 |
| --- | --- | --- | --- |
| 1 | Linux에서 KickCAT 버전 선택·고정, 빌드 및 기본 Slave 시뮬레이션 실행 | 기본 소프트웨어 Slave 실행, 사용 revision과 재현 절차 기록 | 완료 (2026-09-14) |
| 2 | Windows PySOEM과 Linux KickCAT을 물리 케이블로 연결 | Slave 검색·식별 → PDO 매핑 및 SAFE-OP/OP 전환 → 1,000회 PDO 왕복 WKC=3, 테스트 ESI 보정 포함 | 완료 (2026-09-14) |
| 2-1 | 명시적 SDO 읽기·쓰기 검증 | PRE-OP 읽기·쓰기·복원 및 PDO 회귀 통과. Abort 응답 호환성 미해결 | 기본 경로 완료 (2026-09-14) |
| 3 | 기존 VirtualOdBridge와 가상 서보 모델 연결, CMMT 동작 구현 | SDO/PDO·모델 시간 연결 및 CMMT 1축 동작 검증. 오류 응답 TD-001 보류 | 기본 경로 완료 (2026-09-14) |
| 4 | Motion Server와 Axis Panel로 통합 테스트 | 초기화·Enable·이동·정지·Fault Reset 명령 확인 및 MockMaster 비교·회귀. 실제 Fault 주입은 후속 | 기본 경로 완료 (2026-09-14) |

**첫 목표는 물리 케이블을 통해 PySOEM과 KickCAT의 기본 통신을 확인하는 것이다.** KickCAT 자체 예제 마스터의 성공만으로 2단계 통과를 판단하지 않는다. 제품의 마스터는 기존 PySOEMMaster를 유지한다.

MockMaster는 비교·회귀 테스트용으로 유지한다. 현재 제거하거나 축소하지 않으며, 최종 제거 여부는 실제 통신 경로와 자동 테스트 대체가 충분히 검증된 뒤 별도로 판단한다.

목표 주기의 DC·CSP·다축 성능 검증, 통신 누락·재접속 등 오류 복구 확장, 독립 패키징은 기본 통신 및 통합 테스트 이후의 후속 작업이다.

## 8. 현재 완료한 작업과 다음 작업

완료:

- 로컬 저장소 생성 및 GitHub `origin` 연결.
- `main` 브랜치와 `origin/main` 추적 설정.
- 프로젝트 README 작성 및 초기 커밋 업로드.
- 후보의 공식 문서와 KickCAT 주요 코드 조사.
- Windows Master / 별도 Linux KickCAT Simulator의 물리 케이블 연결 구성 합의 (2026-09-14).
- Linux에서 프로젝트 저장소 클론 완료 (사용자 보고). SSH 접속, 저장소 쓰기 권한, main/origin/main 및 KickCAT submodule을 확인했다.
- KickCAT 기준 4단계 진행 순서와 MockMaster 유지 방침 확정.

1단계 구현 및 검증 결과는 [Linux 빌드·실행 안내](RF/RF-001-linux-kickcat.md)에 기록했다. 2단계 결과와 ESI 보정은 [Windows PDO 통신 진단](RF/RF-002-windows-pdo-diagnostic.md)에 기록했다. 2-1단계 기본 SDO 검증 결과는 [SDO 진단](RF/RF-002-1-sdo-diagnostic.md)에 기록했다. Abort 응답의 PacketError 문제는 [TD-001](TD/TD-001-sdo-abort-response.md)에 등록하고 구현을 보류한다. 목표 주기, 축 수, 사용할 NIC, CMMT identity/ESI 및 PDO 구성은 검증 준비 과정에서 확정한다.

## 9. 참고 자료

- [KickCAT 저장소](https://github.com/leducp/KickCAT)
- [시뮬레이션 구조](https://github.com/leducp/KickCAT/blob/master/docs/SIMULATION.md)
- [빌드 및 Windows 요구사항](https://github.com/leducp/KickCAT/blob/master/docs/BUILDING.md)
- [기능 및 제한](https://github.com/leducp/KickCAT/blob/master/docs/FEATURES.md)
- [시뮬레이터 실행 루프](https://github.com/leducp/KickCAT/blob/master/simulation/network_simulator.cc)
- [Windows NIC 구현](https://github.com/leducp/KickCAT/blob/master/lib/src/OS/Windows/Socket.cc)
- [장치 동작 확장 지점](https://github.com/leducp/KickCAT/blob/master/lib/simulation/include/kickcat/simulation/DeviceApp.h)
- [OD 접근 구조](https://github.com/leducp/KickCAT/blob/master/lib/include/kickcat/CoE/OD.h)
- [KickCAT 라이선스](https://github.com/leducp/KickCAT/blob/master/LICENSE)
- [acontis EC-Simulator](https://www.acontis.com/en/ethercat-simulation.html)
- [Beckhoff TE1111](https://www.beckhoff.com/en-us/products/automation/twincat/texxxx-twincat-3-engineering/te1111.html)
- [IBV icECAT Network Simulator](https://www.ibv-augsburg.de/en/products/icnet/ethercat-network-simulation/)
- [Elixir EtherCAT Simulator](https://ethercat.hexdocs.pm/EtherCAT.Simulator.html)
- [ISG 필드버스 연결 설명](https://www.isg-stuttgart.de/en/products/softwareproducts/isg-virtuos/connection-hardware-controls)
- [SOES](https://github.com/OpenEtherCATsociety/SOES)
- [IgH FakeEtherCAT](https://docs.etherlab.org/ethercat/1.7/doxygen/libfakeethercat.html)
- [OPAL-RT EtherCAT Slave](https://www.opal-rt.com/software/software-communication-protocols/ethercat-slave/)

참고 링크의 upstream 내용은 변경될 수 있다. 빌드 검증 시 실제 사용 revision과 결과를 함께 기록한다.

RF-003의 CMMT-AS 1축 / 기본 PDO 및 Unix 소켓 기반 모델 연결 결과는 [RF-003](RF/RF-003-cmmt-model-integration.md)에 기록한다. RF-004 기본 통합까지 완료했으며 TD-001은 보류 상태를 유지한다.

RF-004 기본 통합을 완료했다. [수동 런처와 검증 결과](RF/RF-004-motion-server-axis-panel.md)를 참조한다. TD-001, 실제 Fault 주입·복구 및 성능/재접속 확장은 후속 작업으로 남긴다.


## 10. DT 연동 개발 결정 (2026-09-15)

기본 타당성 검증에서 DT 연동 개발로 진행한다. 기존 1축 직결 벤치는 검증 이력으로 유지한다. 제품 목표는 Motion Server 한 인스턴스와 동일 버스의 실제·가상 장치 그룹, 외부 명령·리드백 라우터 및 Omniverse 연결부다. Motion Server는 수정 없는 독립 패키지로 유지한다.

- [ADR-001 전체 구조](Design/ADR-001-system-architecture.md): 그룹별 장치 ID 매핑과 선택 리드백. 기본 3 Slave 혼합 버스와 서버 호환성은 RF-005에서 검증 완료.
- [ADR-002 전환 정책](Design/ADR-002-mode-switching.md): 정지 전환, 실제→가상 모델 초기화, 가상→실제 현재 실제 상태 수용. 실제 장비 자동 이동 없음.
- [ADR-003 모델 경계](Design/ADR-003-model-interface.md): 기존 가상축·가상 IO 재사용, 향후 FMI 어댑터. 장치 동작은 모델이 계산.

| 후속 항목 | 순서 및 완료 판단 |
| --- | --- |
| [RF-005](RF/RF-005-mixed-bus-feasibility.md) | 혼합 버스·기존 서버 지원 여부를 먼저 검증. 불충족 시 구조 재논의 |
| [RF-006](RF/RF-006-command-feedback-router.md) | 논리 장치 매핑과 선택 명령·리드백 중계 |
| [RF-007](RF/RF-007-mode-switching.md) | 모델 초기화 및 정지 상태 전환·실패 처리 |
| [RF-008](RF/RF-008-omniverse-sync.md) | Omniverse 축·IO 표시와 전환 동기화 |

RF-005 기본 검증은 완료했으며 RF-006~008은 계획/미착수다. FMI 실행 방식은 2026-10-26에 Co-Simulation 및 별도 Model Host로 결정했다(ADR-003). 당시에는 제품의 FMI 지원 버전 범위, Omniverse 전송 방식, 상세 상태 스키마가 미정이었다. M3 모델 주기 데이터 전송은 [ADR-012](Design/ADR-012-external-model-interface.md)를 따른다. MockMaster 유지 및 TD-001 보류 방침은 변경하지 않는다. 독립 패키징의 후속 Docker 결정은 13절을 참조한다.

## 11. 파라미터 동기화 및 영구 저장 (2026-09-15)

[ADR-004](Design/ADR-004-parameter-sync-persistence.md)에 실제↔가상 파라미터 비교·선택 적용과 가상장치 영구 저장 요구를 기록했다. 모드 전환 상태 동기화와 분리한다. [RF-009](RF/RF-009-parameter-sync.md)는 양방향 적용·검증, [RF-010](RF/RF-010-parameter-persistence.md)은 안정적인 장치 ID 기반 저장·재시작 복원을 담당한다. RF-009는 미착수이며 RF-010은 RF-011 연계 기본 저장/복원을 구현하고 후속 검증 중이다. 저장소는 build·임시 폴더와 분리하며 기본값·영구 파라미터·실행 상태를 구분한다. 현재 저장 계약은 ADR-005/RF-010의 schema 1 JSON, storage.directory, fsync 후 원자적 교체를 따른다.

## 12. 독립 설정과 혼합 장치 구성 (2026-09-15)

[ADR-005](Design/ADR-005-device-configuration.md): 최초에는 같은 .env 문법을 선택했으나 2026-09-22 결정으로 Simulator는 독립 JSON 단일 형식, Motion Server는 기존 .env를 유지한다. Motion Server 설정 자동 읽기·1:1 생성 옵션은 채택하지 않는다. 전체 버스에 실제 축 Slave 0~4·IO 5, 가상 축 6~10·IO 11을 배치하는 예시를 확정했다. Simulator는 로컬 0~5만 생성하고 라우터가 번호 공간을 매핑한다. 기본 3 Slave 혼합 통신은 RF-005에서 완료했으며 12 Slave 확장은 후속이다. [RF-011](RF/RF-011-device-configuration.md)에 독립 JSON 로더·4축 생성 초기 구현과 오프라인 검증을 완료했으며 4축 기본 동작 확인 후 8 ms 주기 안정성 문제가 재현되어 개선이 필요하다.

## 13. Docker 및 Edge 네트워크 배포 (2026-09-15)

[ADR-006](Design/ADR-006-docker-deployment.md)에 Linux Docker Engine·단일 Simulator 컨테이너·host 네트워크·외부 설정/영구 저장소를 초기 배포 방향으로 기록했다. Edge에 LAN 카드를 추가해 Master·Simulator·일반 엔지니어링/DT용 NIC 3개를 사용하며 Omniverse는 별도 PC에서 실행한다. Simulator는 실제 장비 체인 끝에 연결하고 같은 NIC로 프레임을 반환한다. 중간 IN/OUT 전달 기능은 초기 범위에서 제외한다.

[RF-012](RF/RF-012-docker-deployment.md)에 서비스 진입점, 종료·오류 처리, 컨테이너 물리 통신 및 파라미터 복원 검증을 미착수로 등록했다. 기존 서버의 Linux Edge 동시 배치는 검증 전이며, Windows Master와 별도 Linux Simulator의 기본 혼합 버스 검증은 RF-005에서 완료했다. 모델 배포 의존성, 이미지·볼륨 상세와 재시작 정책은 후속 확정한다.

## 14. Simulator JSON 단일 형식 결정 (2026-09-22)

장치별 ID·모델·초기 설정·IO 모듈을 묶어 관리하기 위해 [ADR-005](Design/ADR-005-device-configuration.md)를 JSON으로 변경했다. 각 장치의 필수 slave_index가 가상 Slave 순서를 결정하며 배열 나열 순서는 무관하다. 번호는 0부터 연속이고 영구 id는 별도다. Motion Server .env 자동 읽기와 두 형식 병행은 제외한다. 영구 파라미터는 별도 저장소를 유지한다. 현재 가상축 schema 1 로더를 구현했으며 확정 필드·검증 규칙은 ADR-005와 RF-011을 따른다.

## 15. 현재 구현은 가상축으로 제한 (2026-09-22)

[RF-011](RF/RF-011-device-configuration.md)은 CMMT-AS 다중 가상축과 독립 JSON에 집중한다. [RF-013](RF/RF-013-virtual-io.md)에 가상 IO·CPX 모듈·IO-Link·센서 파라미터 저장을 Pending으로 등록하고 별도 재논의한다. 장기 IO 목표와 실제 IO 혼합 검증 이력은 유지한다. 축은 model.type/mode 및 parameter_set을 사용하며 단위·스케일은 장치 파라미터를 기준으로 한다. 쓰기와 영구 저장은 분리한다.

## 16. 동적 PDO 매핑 후속 등록 (2026-09-22)

[RF-014](RF/RF-014-dynamic-pdo-mapping.md)에 Master SDO 기반 지원 PDO 재매핑, process image·모델 배치 동시 갱신 및 정상 오류 응답 검증을 계획/미착수로 등록했다. RF-004의 동일 기본 구성 재설정과 구분하며 TD-001에 연계한다. 현재 대상은 가상축이고 IO는 RF-013 보류를 유지한다.

## RF-011 초기 구현 (2026-09-22)

직선축 2개·회전축 2개, 축별 parameter_set, JSON --config와 storage.directory를 확정·구현했다. 초기 정지 상태에서 마지막 저장 파라미터를 복원한다. PDO 선택 필드는 없고 동적 재매핑은 RF-014, 기존 모델 제한/회전 정책 개선은 RF-015로 분리한다. 실행·검증 결과와 남은 물리 시험은 RF-011을 기준으로 한다. IO 구현은 RF-013 보류를 유지한다.

## 성능 개선 우선순위 (2026-09-22)

[Python 세부 측정](Validation/RF-011/RF-011-python-timing-20260922.md)에서 IPC 왕복 중 모델 계산이 약 90%를 차지했다. 오프라인 프로파일의 주요 병목은 OD role 전체 검색이다. 다음 작업은 조회 인덱스 개선 후 동일 2축/4축 물리 시험이며, define/overlay 변경 시 인덱스 일관성·누락/중복 오류·축별 OD 독립성을 보존한다. 최적화는 미적용이다. 묶음 IPC는 이후 판단하며 연결 상실의 모든 원인을 이 병목으로 단정하지 않는다.

## OD 조회 최적화 완료 (2026-10-20)

이전 우선순위의 role 조회 인덱스를 Simulator 인스턴스 어댑터로 구현했다. 외부 모델/Motion Server와 C++는 유지했다. [2축/4축 120초 정지 상태 재검증](Validation/RF-011/RF-011-role-index-20261020.md)은 WKC 정상·Fault 없음으로 통과했다. 장시간·이동 부하 및 나머지 완료 기준은 남아 있으며 RF-011 전체 완료는 아니다.

## 사용자 4축 동작 확인 (2026-10-26)

OD 조회 최적화 이후 사용자가 4축 동작 테스트 정상을 확인했다. 10월 20일 자동 정지 상태 계측과 별도 근거로 RF-011에 반영했다. 상세 시간·주기·모드/동시 이동 범위는 제공되지 않았으므로 RF-011의 나머지 완료 기준은 유지한다.

## Docker/.env 실행 전환 (2026-10-26)

FMU 연결 전에 RF-012의 실행 구조를 우선 구현한다. compose.yaml·docker/Dockerfile·비대화형 서비스 실행 관리자를 추가하고 NIC, JSON 경로, 영구 저장 위치, 계측 및 진단 시간 제한을 .env에서 설정한다. 장치 정의 JSON과 영구 파라미터 저장 형식은 유지한다. Docker 경로의 NIC·저장 위치는 환경 설정이 우선하며 원본 JSON은 변경하지 않는다.

Linux 이미지 빌드, 4축 모델 초기화, 분리된 네트워크에서 Slave 시작·healthcheck·docker stop, 관리/점유 NIC 거부와 설정 단위 테스트를 확인했다. 런타임 이미지에는 기존 빌드 바이너리·모델 스냅샷을 포함한다. 소스부터의 이미지 빌드, 물리 PDO/WKC·재생성 후 저장 복원 및 ADR-003 모델 장애 시 Slave 유지의 완전한 구현은 후속이다. RF-012 전체 완료는 아니다.

## 다음 구현: CiA402 프로파일과 자체 모델 어댑터 (2026-10-26)

[ADR-007](Design/ADR-007-cia402-profile-adapters.md)과 [RF-016](RF/RF-016-cia402-profile-adapter.md)을 따른다. 공통 프로파일 및 F-KR Internal 어댑터부터 분리하며 CMMT 호환 identity와 기존 모델 동작을 유지한다. FMU 연결은 후속이다. 폴더 구조는 src/ethercat_slave + src/functional_model로 확정했다. 기능 모델 내부에 CiA402 프로파일·어댑터·동작 모델을 두며 코드 이관은 아직 수행하지 않았다. 현재 운영 설정은 루트 .env 단일 형식이며 과거 JSON 계획을 대체한다.

### 2026-10-26 RF-016 최초 구조 구현

- src/ethercat_slave 및 src/functional_model로 이관하고 CiA402 프로파일·F-KR Internal 어댑터·동작 모델을 분리했다. CMMT identity·ESI·확장 정보는 device_descriptions에 둔다.
- 외부 Motion Server 모델 스냅샷 런타임 의존과 --model-root를 제거했다. 운영 .env와 저장 파라미터는 유지했다.
- Windows/Linux Python 회귀, 800-cycle 이전 출력 비교, CTest 2개, 4축 IPC, Docker 저장값 검증·분리 network 시작/정상 종료를 통과했다. 실제 EtherCAT 혼합 라인·WKC·이동 시험은 미수행이며 RF-016을 완료로 표시하지 않는다.


## RF-014 완료 (2026-11-05)

[RF-014](RF/RF-014-dynamic-pdo-mapping.md)의 PRE-OP 개별 SDO 재매핑, Slave 전용 매핑 저장·복원, OD 기반 IPC, 오류 격리 및 PP 재개 조건을 구현·검증했다. F-KR/Copley 혼합 검증과 수정 이미지 적용 후 사용자 Motion Server/Axis Panel 수동 정상 동작 확인으로 완료 처리했다. 2026-09-22의 계획/미착수 기록을 대체하는 현재 상태다. 매핑 정보는 기능 모델 IPC로 전달하지 않는다.

## 2026-11-26 — 축 ID 기반 영구 저장 통일

AXIS_PARAMETER_SETS를 제거하고 축 ID로 파라미터와 PDO 매핑 저장소를 연결한다. 파라미터는 state 바로 아래에 유지하며 저장 책임과 파일은 분리한다. 기존 운영 파일을 백업 후 이관하고 설정·저장·복원 및 Docker 회귀를 수행한다. RF-013 5단계 물리 통합 시험과 구분한다. [검증 기록](Validation/Axis-ID-Storage-20261126.md).

2026-11-26 RF-022: 승인된 1~5단계(C++ FMU 2개·어댑터·Docker 자동 회귀·물리 통합)를 완료했다. 새 이미지로 원래 구성 정상 복귀, 저장·Host 장애/복구를 확인했다. [물리 결과](Validation/RF-022/stage5-20261126.md). [단계별 근거](Validation/RF-022/stage1-4-20261126.md).

## 2026-11-30 — 사용자 승인 RF-023 완료

사용자의 RF 등록·구현 명시 요청에 따라 [RF-023 로그 개선](RF/RF-023-runtime-logging.md)을 예외적으로 수행했다.
System / Device / Debug 분류·출력 제어, Docker 회귀 및 실제 3축+CPX/Loader OP/WKC 확인 완료.
다른 RF 보류와 Demo 이후 확장 경계는 유지한다.
