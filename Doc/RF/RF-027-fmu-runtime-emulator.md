# RF-027 — FMU Runtime Emulator

- 현재 상태: **완료**
- 상태 상세: M3 Phase 1 · 1~5단계 구현·검증 완료 · 2026-12-21
- 등록일: 2026-12-21
- 선행 작업: [RF-026](RF-026-external-model-communication.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

Edge-ubuntu에서 실제 Linux FMU를 실행해 Omniverse 없이 M3 통신·시간 제어·복구를 시험한다.

## 내부 구조와 Omniverse 이전 범위 — 설계 합의

Emulator는 M3의 외부 실행부 역할을 맡는다. DTC와는 [RF-026](RF-026-external-model-communication.md)의 UDP 계약으로 연결한다. 아래 네 모듈은 기능별 책임을 구분한다. Omniverse에 이식할 통신·실행 연동 코드는 DTC 프로젝트가 [RF-035](RF-035-dtc-omniverse-extension.md)의 범용 Extension으로 제공한다. Emulator는 별도 시험용으로 유지한다.

```text
DTC  ↔  UDP  ↔  Communication Module
                       ↕ 전체 입력·출력 이미지, 관리 요청·결과
                Simulation Runtime
                       ↕ 공통 모델 신호, 실행 제어
                Model Wrappers
                       ↕ 모델별 변수와 값
                FMI Runner (FMPy)
                       ↕ FMI 3.0 Co-Simulation
                동작 모델 인스턴스
```

| 모듈 | RF-027에서 담당하는 일 | Omniverse 이전 시 처리 |
| --- | --- | --- |
| [Communication Module](../../src/fmu_runtime_emulator/communication/runtime.py) | RF-026의 외부 실행부 모듈로 세션·WD, 전체 이미지 교환, 제어 요청·응답 및 중복 처리를 담당한다. | 기존 모듈과 바이너리 계약을 재사용한다. FMPy·ovFMI·USD 호출은 통신 모듈 밖에 둔다. |
| Simulation Runtime | 모델 구성 해석과 인스턴스 관리, 생성·초기화·종료, 공통 Step 진행, Benchmark 및 실행 실적 집계를 담당한다. | 실행 정책과 상태 전이, 시간·오류 보고 규칙을 재사용한다. 모델 탐색·초기화와 실행 순서는 USD Stage 및 PhysX 연동에 맞춘다. |
| Model Wrappers | F-KR CMMT, Copley, 복동 실린더, 아날로그 지연 모델의 변수명·자료형·단위·설정 방법을 공통 신호와 연결한다. | 모델별 매핑의 의미를 유지한다. 대상 환경에서 재사용 가능한 변환 로직을 옮기고 USD 속성 연결을 검증한다. |
| [FMI Runner](../../src/functional_model/runtime/fmi/runner.py) | FMPy로 FMU를 인스턴스화하고 FMI 변수 읽기·쓰기, Step 실행 및 자원 해제를 수행한다. | FMPy 호출 경로를 ovFMI의 공개 인터페이스로 교체한다. 실제 호환성과 성능은 [RF-034](RF-034-omniverse-runtime-integration.md)에서 검증한다. |

### 실행 경계

- DTC의 Simulation Time Manager가 Benchmark 필요 여부와 운전 배율을 결정하고 누적 목표 Step을 보낸다. 외부 Simulation Runtime은 요청받은 측정을 수행하고 목표까지 공통 2 ms Step으로 진행한다. 운전 배율을 자체적으로 조정하지 않는다.
- DTC 공통 어댑터는 OD·I/O 채널과 공통 신호 사이를 변환한다. 외부 Wrapper는 공통 신호와 동작 모델 사이를 변환한다. FMU별 차이를 DTC에 추가하지 않는다.
- 통신 처리는 모델 계산과 독립적으로 유지한다. Simulation Runtime은 Step 경계에서 최신 전체 입력을 적용하고 모든 참여 모델이 같은 Step을 완료한 경우에만 결과를 게시한다. 공통 Step 실패 시 마지막 일관된 출력과 완료 Step을 유지하고 실행 장애를 보고한다.
- Emulator용 Docker 구성과 시험 도구는 개발 환경에 남긴다. Omniverse 전환 시 DTC 쪽 변경 없이 같은 제어 절차와 주기 데이터 계약을 사용할 수 있도록 한다.

## 모델 구성과 설정 — 설계 합의

**M3 DTC에서 `DEVICE_SIMULATOR_AXIS_MODELS`를 제거한다.** 가상장치에 연결할 동작 모델은 외부 실행부에서 인스턴스별로 선택한다. 기존 Soft ESC v1.0의 로컬 FMU 실행 설정과 운영 파일은 그대로 유지한다.

| 설정 위치 | 담당하는 내용 |
| --- | --- |
| DTC `.env` | EtherCAT 장치 순서·프로파일, 축 이름(`DEVICE_SIMULATOR_AXIS_NAMES`)과 직선·회전 구분(`DEVICE_SIMULATOR_AXIS_MODES`), CPX 모듈·채널과 모델 신호 연결, Time Gearing 설정 |
| Emulator `.env` | UDP 수신 주소·포트, 설정 파일과 모델 디렉터리 위치 등 실행 환경 |
| `emulator/models.json` | 인스턴스별 고유 이름, 프리셋 ID, 운전 조건·초기 조건(`instance_config`) |
| `emulator/model_presets/` | M3 축 프리셋. `motor_controller/f_kr_cmmt/` 및 `motor_controller/copley/`에서 FMU 파일명, Wrapper, 직선·회전 모드를 관리한다. |
| `model_presets/` | 복동 실린더·아날로그 지연의 기존 I/O 프리셋을 읽는다. |
| `model_artifacts/` | 프리셋이 참조하는 실제 FMU 파일 |

DTC와 Emulator는 서로의 설정 파일을 읽지 않는다. DTC가 관리하는 OD·PDO와 파라미터 저장소, EtherCAT Slave 번호 및 CPX 채널 번호는 Emulator 설정에 넣지 않는다. 같은 프리셋을 여러 번 사용해도 각 인스턴스는 독립된 동작 모델 상태를 갖는다.

### 모델 프리셋과 인스턴스 예시

M3 축 프리셋 예시(`motor_controller/f_kr_cmmt/f_kr_cmmt_linear.json`)

```json
{
  "schema_version": 2,
  "id": "f_kr_cmmt_linear",
  "model": "f_kr_cmmt",
  "fmu": "FKrCmmtLinear-v2-linux.fmu",
  "wrapper": "f_kr_cmmt",
  "config": {"mode": "linear"}
}
```

F-KR 직선·회전 프리셋은 `f_kr_cmmt_linear`와 `f_kr_cmmt_rotary`다. Copley는 직선축에 `copley_drive_sim`, 회전축에 `copley_drive_sim_rotary`를 사용한다. 복동 실린더는 `cylinder_100mm`의 치수·질량·센서 폭을, 아날로그 지연은 `analog_delay_16ms`의 지연 시간을 재사용한다. v1.0의 I/O 로더는 프리셋 경로의 모든 JSON을 검사하므로 M3용 프리셋과 기존 스키마의 검색 범위를 분리해 기존 실행을 보존한다.

`emulator/models.json` 예시 — 직선축 3개와 실린더 2개

```json
{
  "schema_version": 1,
  "instances": [
    {"name": "virtual-axis-0", "preset": "f_kr_cmmt_linear"},
    {"name": "virtual-axis-1", "preset": "f_kr_cmmt_linear"},
    {"name": "virtual-axis-2", "preset": "f_kr_cmmt_linear"},
    {
      "name": "loader1",
      "preset": "cylinder_100mm",
      "instance_config": {"supply_gauge_pressure": 600000, "opposing_force": 0, "initial_position": 0}
    },
    {
      "name": "loader2",
      "preset": "cylinder_100mm",
      "instance_config": {"supply_gauge_pressure": 600000, "opposing_force": 0, "initial_position": 0}
    }
  ]
}
```

### 연결 및 구성 변경

- DTC는 장치 프로파일과 연결 신호에서, Emulator는 선택한 모델과 Wrapper에서 공통 인터페이스를 결정한다. [RF-026](RF-026-external-model-communication.md)에 따라 요청한 인스턴스 이름·Interface Type·양방향 데이터 길이를 대조하고 DTC 요청 순서로 교환한다. Emulator에만 있는 추가 인스턴스는 허용한다.
- DTC는 [ADR-013](../Design/ADR-013-drive-model-interface.md)에 따라 축 모드로 OD 원시값을 m 또는 rad 기준으로 변환한다. 직선축과 회전축은 같은 Drive 인터페이스와 길이를 쓰므로 세션 수립만으로 단위 불일치를 검출할 수 없다. 배포 검증에서 축 이름별 모드와 프리셋의 단위를 대조한다.
- [RF-031](RF-031-simulation-time-manager.md)의 자동 Benchmark는 DTC가 알 수 있는 장치·인스턴스·인터페이스 구성 변경을 기준으로 한다. DTC 구성을 유지하고 외부 FMU만 교체한 경우에는 수동 재측정 경로를 사용한다.
- Omniverse에서는 인스턴스 목록을 USD Stage, 인스턴스를 Prim, 프리셋을 Asset/Reference, 개별 조건을 USD 속성에 대응시킨다. 실제 바인딩은 RF-034에서 검증한다.

## 기존 FMU 호환성과 지원 범위 — 설계 합의

Linux용 FMI 3.0 Co-Simulation FMU 5개를 대상으로 한다. 호환성은 FMU와 외부 Wrapper를 합친 동작으로 평가한다. DTC는 동일한 공통 인터페이스를 사용하며 제조사별 분기를 두지 않는다. 아래 표는 구현 목표이며 M3 검증 결과는 아니다.

| 동작 모델 | 공통 인터페이스 | 지원 목표 |
| --- | --- | --- |
| F-KR CMMT Linear / Rotary | CiA 402 Drive `0x0001` | 직선·회전 모두 [ADR-013](../Design/ADR-013-drive-model-interface.md)의 필수 기능에 완전 호환. CSP는 선택 기능 |
| Copley Drive Sim | CiA 402 Drive `0x0001` | [RF-017](RF-017-copley-fmu.md)의 기존 PP 중심 기능으로 제한. 필수 모드를 모두 지원하는 모델로 분류하지 않음 |
| 복동 실린더 | Double Acting Cylinder `0x0101` | 전진·후진 명령과 양단 센서 계약에 완전 호환 |
| 아날로그 지연 | Analog Delay `0x0201` | 부호 있는 Int16 입력·출력과 모델 시간 기준 지연 계약에 완전 호환 |

### F-KR CMMT

RF-027 완료 당시 두 FMU는 입력 17개와 출력 4개를 제공했다. 당시 Wrapper는 공통 입력 `quick_stop_mode`, `software_position_limit_min`, `software_position_limit_max`를 기존 FMU의 `quick_stop_option`, `position_min`, `position_max`에 각각 연결했다. 이때 자료형과 단위는 유지했다.

[RF-029](RF-029-cia402-drive-common-adapter.md) 3단계부터 두 프리셋은 [TD-009](../TD/TD-009-f-kr-fault-reset-rising-edge.md) 및 TD-010을 적용한 v2를 사용한다. Wrapper는 공통 변수명을 직접 사용하며 v1 대체 경로는 없다. [연동 검증 결과](../Validation/RF-029/2026-12-21-drive-adapter.md)에 검증 범위를 기록했다.

### Copley Drive Sim

- 직선·회전축의 PP, Enable·Disable, Fault·Fault Reset을 유지한다. 프로파일 가속도와 감속도는 같은 값만 지원한다.
- PV·Jog·CSP 및 실제 Homing은 지원하지 않는다. 기존 호환 동작대로 Statusword B15(Referenced)를 항상 1로 제공한다. 이는 Homing 수행 또는 완료의 근거가 아니다. Halt는 기존대로 FMU에 전달할 때만 Controlword B8을 무시한다.
- [기존 어댑터](../../src/functional_model/cia402_drive/adapter/copley.py)의 모델 고유 단위 변환과 제어·상태 비트 보완은 외부 Wrapper가 담당한다. DTC의 OD 원시값과 공통 물리량 사이 변환은 공통 어댑터에 유지한다. 미지원 모드를 구현하기 위한 별도 운동 제어 로직은 추가하지 않는다.
- 세션에서 Drive 인터페이스가 일치해도 개별 운전 모드의 지원까지 보장하지 않는다. RF-029의 호환성 표에서 직접 지원·Wrapper 보완·미지원·미확인을 구분한다.

### Remote I/O

- 복동 실린더는 기존 FMU를 사용한다. Wrapper는 `extend`·`retract`를 `extend_command`·`retract_command`에 쓰고 `extended_sensor`·`retracted_sensor`를 `extended`·`retracted`로 반환한다. 위치·속도·압력·공압력 등 추가 출력은 향후 Omniverse 내부에서 활용할 수 있도록 두며 DTC로 전송하지 않는다.
- 아날로그 지연은 기존 FMU의 `command`와 `feedback`을 Int16 그대로 연결한다. `analog_delay_16ms`는 공통 2 ms Step 기준 8 Step 후 입력값을 반환한다. 실제 경과 시간과 구분한다.
- [RF-030](RF-030-remote-io-common-adapter.md)에서 CPX 채널 바인딩과 EtherCAT을 통한 신호 전달을 검증한다.

## Benchmark와 운전 초기화 — 설계 합의

### 대표 동작으로 부하 측정

측정 여부와 배율 상한은 DTC가 결정한다. 최초 측정·구성 변경에 따른 자동 측정과 수동 재측정 모두 [RF-026](RF-026-external-model-communication.md)의 `BENCHMARK` 요청을 사용한다. DTC는 요청 데이터에 측정할 공통 Step 수만 지정한다. 각 Wrapper가 해당 인스턴스의 시험 입력을 생성하며 Simulation Runtime은 운전에 참여하는 전체 모델을 같은 2 ms Step으로 진행한다.

| 동작 모델 | Benchmark 중 대표 동작 |
| --- | --- |
| F-KR CMMT 직선·회전 | Enable과 가상 Homing 후 PP 반복 운전 |
| Copley Drive Sim | Enable 후 기존 지원 범위에서 PP 반복 운전 |
| 복동 실린더 | 전진·후진 반복 |
| 아날로그 지연 | 입력값을 주기적으로 변경 |

- `BENCHMARKING` 동안 일반 운전 입력의 적용을 차단한다. 시험 지령은 Emulator 내부에서만 사용하며 시험 중간 출력을 운전 피드백으로 게시하지 않는다. 측정과 초기화 중에도 UDP 주기 교환과 Watchdog 감시를 유지한다.
- 요청한 횟수만큼 전체 모델의 공통 Step을 실행하고 완료 Step 수와 실제 계산 시간(µs)을 반환한다. 인스턴스 생성·종료 및 운전 초기화 시간은 측정에서 제외한다. 시험 Step과 실행 시간을 운전용 누적값에 더하지 않는다.

### 운전 초기화와 재연결

| 상황 | 처리 |
| --- | --- |
| Benchmark 수행 후 `INITIALIZE` | 시험 인스턴스를 종료하고 동일한 프리셋과 인스턴스 설정으로 운전용 FMU를 새로 생성한다. Wrapper 상태도 새로 초기화한다. FMI Reset이나 상태 저장·복원 기능에 의존하지 않는다. |
| Benchmark를 생략한 신규 기동 | `INITIALIZE` 절차는 유지한다. 아직 시험이나 운전을 수행하지 않았고 초기 조건이 유효한 인스턴스는 재사용할 수 있다. |
| 기존 운전 모델을 유지한 단순 통신 재연결 | 모델 상태와 `simulation_id`를 유지한다. 신규 기동 초기화를 일괄 적용하지 않으며 [RF-032](RF-032-external-model-fault-recovery.md)의 복구 조건을 따른다. 이전 운전을 자동 재개하지 않는다. |

운전 초기화 시 전체 모델의 초기 조건과 출력이 유효한지 확인한다. 모델을 재생성했다면 `simulation_id`를 갱신한다. 운전용 완료 Step과 누적 실행 시간을 모두 0으로 설정하고 새 초기 출력과 함께 `READY`를 보고한다. 초기화 실패 시 운전 준비 완료를 보고하지 않는다.

DTC는 `INITIALIZE` 완료 응답과 해당 `READY` 피드백을 모두 확인한 뒤 `START`를 요청한다. `START` 완료 응답과 `RUNNING` 피드백을 확인한 후에만 운전 목표 Step을 진행한다. Benchmark에서 사용한 Enable이나 PP 지령은 운전으로 이어지지 않는다.

## 구현 범위

- 기존 [Fmi3Runner](../../src/functional_model/runtime/fmi/runner.py)와 FMPy를 활용한다. 독립 Docker 이미지와 실행·종료 스크립트, 모델 인스턴스 설정을 제공한다.
- RF-026의 실행부 역할로 세션을 수립하고 모델의 초기 출력을 먼저 보낸다. 입력 이미지 하나를 공통 경계에서 적용하고 2 ms 고정 Step으로 누적 목표까지 실행한다.
- 완료된 전체 출력과 누적 실행 시간, `simulation_id`·`simulation_status`·`simulation_error_code`를 반환한다. 실행부가 모델 재생성과 단순 재접속을 구분한다. DTC의 자동 측정과 수동 재실행 요청을 같은 절차로 처리해 결과를 반환하고, 운전 초기화 요청 시 시험 상태를 제거한다. 기동 또는 재생성만으로 측정하지 않는다. 배율과 목표는 DTC가 결정한다.
- 모델 장애, 지연과 재연결을 재현할 수 있는 시험 경로를 제공한다. 필수 전이·장애 대응은 RF-029·032의 양단 시험과 연결한다.

## 구현 계획

| 단계 | 구현 범위 | 검증 기준 |
| --- | --- | --- |
| 1. 모델 구성 관리 | 프리셋, `emulator/models.json`, 설정 검증 및 FMU 탐색 | 잘못된 설정 거부, 동일 프리셋의 다중 인스턴스와 기존 설정 호환 |
| 2. Model Wrappers | F-KR 직선·회전, Copley, 복동 실린더, 아날로그 지연 및 기존 FMI Runner 연결 | Linux FMU 5개의 독립 동작과 공통 입출력 계약 |
| 3. Simulation Runtime | 모델 생명주기, 공통 2 ms Step, 누적 목표, 대표 동작 측정과 운전 초기화 | 복수 모델의 동기화, 중복·건너뛴 목표, 측정 후 초기 상태 복원 |
| 4. Communication 통합 | RF-026 외부 실행부 연결, 비동기 통신 및 장애 보고 | 모의 DTC와 실제 UDP 교환, WD, 계산 지연·장애·재연결 |
| 5. Docker 통합 검증 | 독립 이미지, Compose, 실행·종료 스크립트 및 혼합 구성 | Edge-ubuntu 컨테이너에서 반복 기동·장시간 운전 및 구성별 성능 측정 |

기본 시험은 F-KR 직선축 1개로 시작한다. 동일 모델 3축, 5종 FMU 혼합, DT Demo 구성(직선축 3개와 실린더 2개)으로 확대한다. 1~4단계는 모의 DTC를 사용하며 물리 EtherCAT 버스와 운영 컨테이너를 사용하지 않는다.

## 완료 기준

- [x] 모의 DTC에 `DEVICE_SIMULATOR_AXIS_MODELS`가 없는 구성으로 연결한다. 인스턴스별 프리셋·단위·초기 조건과 동일 프리셋의 상태 독립성을 확인하고 기존 v1.0 설정의 로딩을 회귀 시험한다.
- [x] 통신 모듈이 모델 실행 API에 의존하지 않으며 모의 DTC에서 기존 RF-026 규격으로 세션·제어·주기 교환을 완료한다. 모델별 변환과 FMPy 호출은 각각 Wrapper와 FMI Runner 경계에서 검증한다.
- [x] Edge-ubuntu의 독립 컨테이너에서 모의 DTC와 첫 상태 및 실제 FMU 입출력을 교환한다. 시작과 종료를 반복해도 운영 설정·저장소에 영향이 없다.
- [x] 모의 DTC와 F-KR 두 FMU의 입력명 변환 및 PP를 확인한다. Copley는 직선·회전 PP, Enable·Disable, Fault·Fault Reset, 가감속 제약, B15와 Halt 처리를 검증하고 제한 사항을 기록한다.
- [x] 복동 실린더의 명령·센서 매핑과 아날로그 지연의 음수·0·양수 및 16 ms 지연을 확인한다.
- [x] 중복 목표는 재실행하지 않고 건너뛴 목표까지 남은 횟수만 계산한다.
- [x] 같은 완료 Step의 출력만 게시하고 실행 실적을 반환한다. 대표 동작이 실제로 수행되는지 확인하고 요청한 공통 Step 수와 측정 시간을 대조한다. 측정·초기화 중에도 WD가 진행되고 시험 출력이 운전 피드백에 섞이지 않는다.
- [x] Benchmark 후 생성한 운전 모델을 같은 설정으로 새로 기동한 모델과 비교한다. 초기 출력과 동일한 첫 입력에 대한 응답이 일치하고 시험 지령·지연 이력·경과 시간이 남지 않는다. 운전용 Step과 누적 시간은 0에서 시작한다.
- [x] 측정 생략 기동과 단순 재연결을 구분한다. 모델 재생성 시 실행 환경 ID가 바뀌고 단순 재연결 시 유지되는지 확인한다. 초기화에 실패하거나 명시적 `START`가 없으면 운전이 시작되지 않는다.

Windows 노트북의 Linux Docker에서 확인한 5개 FMU 단독 실행은 사전 근거다. 실제 ovFMI·USD·PhysX 연동과 최대 지원 배율은 RF-034에서 다시 검증한다.

## 검증 기록

[2026-12-21 · 1~4단계 검증 기록](../Validation/RF-027/2026-12-21-emulator.md) — Edge-ubuntu에서 Linux FMU 5종과 모의 DTC를 사용했다.

[2026-12-21 · 5단계 Docker 통합 검증](../Validation/RF-027/2026-12-21-docker.md) — 전용 이미지에서 M3 자동 시험 51건, 구성별 반복 기동 및 실제 UDP 연속 시험을 통과했다. 실행 방법은 [Emulator 안내](../../emulator/README.md)에 정리했다. 물리 EtherCAT 연동과 실제 Omniverse는 각각 RF-033과 RF-034에서 확인한다.
