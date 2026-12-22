# RF-032 — 외부 모델 장애 처리 및 복구 (External Model Fault & Recovery)

- 현재 상태: **완료**
- 상태 상세: M3 Phase 3 · 1~5단계 검증 완료 · Windows Motion Server 물리 회선 장애 6종 및 복구 확인 · 2026-12-22
- 등록일: 2026-12-21
- 선행 작업: [RF-029](RF-029-cia402-drive-common-adapter.md), [RF-030](RF-030-remote-io-common-adapter.md), [RF-031](RF-031-simulation-time-manager.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md) · [ADR-008](../Design/ADR-008-diagnostic-fault.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

통신 장애, 정상적으로 계산된 장치 Fault, 공통 모델 실행 실패를 구분한다. 모델 응답을 잃어도 정상인 EtherCAT 경로를 유지하고 이전 축 운전의 자동 재개를 막는다.

## 구현 범위

- RF-026의 통신 상태와 RF-031의 성능 감시를 기존 진단·로그에 연결한다. 통신 WD 진행, 모델 계산 완료, 개별 명령 수락을 구분한다.
- 유효한 개별 Drive Fault는 해당 축에만 반영한다. 공통 Step 완료 불가 또는 지속적인 성능 미달은 동일 시계의 전체 가상장치에 Model Execution Fault로 반영한다. 부분 결과는 게시하지 않는다.
- 단절 시 DTC는 합성 Fault를 표시한다. 외부 실행부의 축별 Wrapper가 동작 모델의 기존 입력을 사용해 이전 운전을 취소하고 복구 전 재개를 차단한다. 모델 유지와 재생성을 구별해 위치·상태·시간 기준을 재확인한다.
- 통신 장애 중 DI·AI는 마지막 유효값을 유지한다. 단순 통신 복구 후 최신 유효 DO·AO를 반영한다. 전체 Model Execution Fault는 통신 복구나 개별 축 Reset만으로 해제하지 않는다.

## 기존 운전 취소 — 방안 B 합의

DTC는 장애를 검출하고 취소 결과를 확인한다. FMU Runtime Emulator와 추후 Omniverse 실행부에서는 각 축의 Wrapper가 동작 모델에 맞는 취소 동작을 수행한다. DTC는 EtherCAT에서 받은 Controlword나 목표값을 취소용으로 덮어쓰지 않는다. 모든 FMU에 별도의 취소 입력을 요구하지 않는다.

| 발생 조건 | 취소를 시작하는 주체와 처리 |
| --- | --- |
| 통신 Watchdog 만료 | DTC는 만료된 세션의 입력 송신을 중단한다. 실행부는 자체 Watchdog이 만료되면 DTC의 요청을 기다리지 않고 취소한다. 단방향 단절도 포함한다. |
| 통신이 유효한 상태에서 지속적인 성능 미달 | DTC는 목표 Step 증가를 중단하고 실행부에 명시적으로 실행 중단을 요청한다. 실행부는 밀린 목표를 계속 처리하지 않고 기존 운전을 취소한다. 일시 지연 Warning만으로 취소하지 않는다. |
| 공통 Step 계산 실패 | 실행부는 부분 결과를 폐기하고 추가 실행을 차단한다. 모델 상태가 불확실해 취소를 확인할 수 없으면 미확인 상태를 유지한다. |

[RF-031 물리 회선 시험](../Validation/RF-031/2026-12-22-physical.md)에서 목표 Step을 고정해도 CPU 제한 해제 후 완료 Step이 기존 목표까지 증가했다. 시험 당시 축은 정지·Disable 상태였다. 목표 증가 중단이나 DTC의 합성 Fault만으로 이동 취소가 확인되지는 않는다.

- **F-KR CMMT** Wrapper는 기존 Disable 동작을 사용해 운전을 취소한다. 모델 자체 Fault는 임의로 해제하지 않는다.
- **Copley** Wrapper는 제한된 PP 지원 범위에서 기존 목표가 다시 실행되지 않도록 차단한다. Disable 뒤에도 목표가 남을 수 있으므로 Enable만 다시 주었을 때 이동하지 않는지 검증한다.
- 실행부는 각 축의 취소 결과를 확인해 DTC에 알린다. 요청 접수, WD 갱신, 세션 재수립만으로 취소 완료를 판정하지 않는다. 확인할 수 없는 축은 운전 재개를 차단한다.
- 취소 후에는 이전 궤적과 유지된 Enable·운전 입력의 재실행을 막는다. 기존 [축 복구 절차](../Design/ADR-013-drive-model-interface.md)에 따라 복구 조건 충족 후 새 Fault Reset, 준비 전이, 명시적 Enable, 새 운전 명령을 요구한다. 통신 복구 후 Remote I/O 처리는 [ADR-012](../Design/ADR-012-external-model-interface.md)를 따른다.

### 취소와 공통 Step 경계

지속 지연으로 공통 실행 장애가 발생하면 DTC는 새 목표를 누적하지 않는다. 송신하는 `MODEL_INPUTS.target_step`은 장애 검출 시 마지막으로 확인한 완료 Step으로 고정한다. 실행부는 같은 세션에서 더 큰 패킷 순번으로 더 낮은 목표가 오면 미처리 목표를 취소한다. 이전 패킷은 폐기한다. 이미 완료한 Step은 되돌리지 않는다. 이 처리는 DTC와 실행부 양쪽에서 지원해야 한다.

유지 모델의 `READY`는 공통 Step 경계에서 전체 출력이 일치하고 Wrapper가 이전 명령의 실행을 차단한 상태다. 정지 속도 확인은 두 번째 단계에서 수행한다. 한 축만 별도로 진행시키지 않도록 `START` 이후 첫 공통 Step에서 기존 명령보다 먼저 Disable을 적용하고 속도와 상태를 확인한다. 정지가 확인되지 않으면 해당 Step의 결과를 게시하지 않고 전체 실행을 차단한다. 검증 도중에도 이전 명령으로 운전할 수 없다.

## 모델이 유지된 경우의 복구 — 방안 A 합의

DTC와 외부 실행부가 계속 동작하고 UDP 통신만 단절된 경우, 모델의 연속성과 기존 운전 취소를 확인하면 DTC가 **현재 모델 위치를 자동 수락**하고 공통 Simulation Clock을 재개한다. 축의 합성 Fault는 유지한다. 모델이 재생성되면 [ADR-008의 사용자 위치 수락 절차](../Design/ADR-008-diagnostic-fault.md)를 따른다.

### 복구 순서

1. DTC가 새 Session ID로 자동 재연결한다. 구성을 다시 검증하고 새 세션의 첫 유효 `MODEL_OUTPUTS`를 받아 통신을 `ACTIVE`로 전환한다. 이전 세션의 패킷과 대기 명령은 폐기한다.
2. 장애 전과 동일한 모델 구성·`simulation_id`, 전체 모델의 일관된 최종 완료 Step과 유효한 피드백, Wrapper의 기존 운전 취소 결과를 확인한다. 공통 Model Execution Fault가 없어야 한다.
3. 단절 직전 DTC가 받은 위치와 취소 후 모델이 보고한 위치가 다를 수 있다. 위 조건을 충족하면 현재 모델 위치를 새 기준으로 자동 수락하고 위치·속도·모드 피드백을 갱신한다. 마지막 수신 위치로 되돌리지 않는다.
4. [RF-027](RF-027-fmu-runtime-emulator.md)의 단순 재연결 경로에서는 `BENCHMARK`와 `INITIALIZE`를 생략한다. 실행부가 유지된 모델의 준비 완료를 `simulation_status = READY`로 보고하면 DTC가 기존 `START`를 요청한다. `START` 완료 응답과 새 세션의 유효한 `RUNNING` 피드백을 모두 확인한 뒤 목표 Step을 증가시킨다. 신규 기동의 초기화 절차는 유지한다.

`simulation_id` 일치만으로 자동 수락하지 않는다. 모델 재생성, 계산 도중 단절에 따른 상태 불일치, 취소 미확인 또는 공통 실행 장애가 있으면 자동 복구를 차단한다. 통신 재연결이나 축 Reset으로 이 조건을 우회할 수 없다.

### 시계와 장치별 동작

| 대상 | 단순 통신 복구 시 처리 |
| --- | --- |
| Simulation Clock | 실행부가 확인한 최종 완료 Step을 유지하고 목표 Step을 같은 값으로 설정한다. 이전 미처리 목표와 단절 시간은 계산에 더하지 않는다. |
| Time Gear | 장애 직전 적용 배율과 유효한 Benchmark 결과를 유지한다. [RF-031](RF-031-simulation-time-manager.md)에 따라 실효 배율과 지연 감시 이력을 새 기준점에서 다시 시작한다. DTC 재기동 시 1배로 시작하는 정책은 그대로 유지한다. |
| 가상축 | 현재 위치를 수락해도 Fault를 자동 해제하지 않는다. 복구 후 새 Fault Reset → Switched On 준비 → 명시적 Servo On → 새 운전 명령 순서로 재개한다. 모델 자체 Fault도 임의로 지우지 않는다. |
| Remote I/O | 축 Reset을 기다리지 않는다. 첫 전달 가능한 입력에 최신 유효 DO·AO를 적용하고 DI·AI는 새 유효 피드백으로 갱신한다. OP 이탈 중이거나 OP 복귀 후 새 유효 RxPDO가 없으면 해당 station에 OFF·0을 적용한다. |

예를 들어 2배 운전 중 단절 직전 목표가 10,005 Step이고 실행부가 취소 후 확인한 최종 완료값이 10,000 Step이면, 5초간 단절됐더라도 목표를 10,000 Step으로 맞춘다. 공통 Step 2 ms 기준 시뮬레이션 시간 20초부터 2배로 진행한다.

## 모델 재생성 및 공통 실행 장애 복구 — 방안 B 합의

공통 실행 장애가 발생하거나 운전 중 외부 실행부가 재시작해 모델이 바뀌면 사용자가 DTC에서 명시적으로 복구를 요청한다. 단순 단절과 개별 드라이브 Fault는 각각 앞의 자동 복구 절차와 기존 축 Fault Reset으로 처리한다.

1. **원인 확인** — DTC 로컬 CLI에서 장애와 실행부 상태를 확인한다. 실행부가 종료됐거나 응답하지 않으면 먼저 해당 실행부를 재기동하고 UDP 세션과 구성을 다시 확인한다. DTC와 정상인 EtherCAT 통신은 유지한다.
2. **복구 요청** — 사용자가 원인을 해소하고 로컬 CLI에서 실행을 요청한다. DTC 내부에서 [기존 Simulation Control](RF-026-external-model-communication.md)의 `INITIALIZE`와 `START`를 선택한다. 명령 코드, 메시지, 페이로드, 작업 식별 및 재시도 규칙은 유지한다. 부하 해소, 세션 재연결, 축 Reset만으로 공통 실행 장애를 해제하지 않는다.
3. **모델 검증** — 실행부가 기존 운전 취소와 전체 모델의 연속성을 확인한 뒤 `READY`를 보고하고 DTC가 동일한 실행 환경과 유효한 최종 출력을 확인하면 초기화 없이 `START`를 요청한다. `FAULT` 또는 재기동으로 재생성이 필요하면 `INITIALIZE`를 요청한다. 실행부는 `FAULT`에서 이 명령만 허용한다. 초기화 완료 응답과 이후 유효한 `READY` 이미지에서 새 실행 환경, 초기 출력, 완료 Step·누적 실행 시간 0을 확인한다. 실패·거부 또는 확인 미완료 시 운전 차단을 유지한다.
4. **위치 확인과 재개** — 재생성된 축은 현재 복구 세션의 위치를 확인하고 수락한다. 보류한 축은 운전 차단을 유지한다. `START` 완료와 그 이후의 `RUNNING`을 모두 확인한 뒤 공통 계산을 재개한다. 축 Fault 해제, 준비 전이, 명시적 Enable과 새 운전 명령은 별도로 필요하다.

| 판단 기준 | 모델 및 시간 처리 |
| --- | --- |
| 지속 지연 후 전체 모델의 일관성과 운전 취소 확인 | 사용자 복구 요청을 거쳐 기존 모델과 `simulation_id`를 유지한다. 현재 위치를 자동 수락하고 최종 완료 Step과 기존 적용 배율을 사용한다. |
| 계산 예외 또는 공통 Step의 일관성 상실 | 같은 시계를 공유하는 전체 동작 모델을 함께 재생성한다. 새 `simulation_id`와 초기 피드백을 확인하고 완료 Step·누적 실행 시간은 0, 배율은 1배로 시작한다. |
| 외부 실행부 재기동으로 이미 모델이 바뀐 경우 | 새 모델의 구성과 초기 상태를 검증하고 재생성된 모델의 위치 수락 및 시간 정책을 적용한다. |

동일 구성에서는 [RF-031](RF-031-simulation-time-manager.md)의 유효한 Benchmark 결과를 재사용한다. 재생성 후 이전 위치로 자동 이동하거나 이전 목표·미처리 Step을 다시 적용하지 않는다. 새 위치 수락은 [ADR-008](../Design/ADR-008-diagnostic-fault.md)에 따라 현재 복구 세션에만 유효하다.

### DTC 로컬 복구 명령

[복구 스크립트](../../scripts/docker/dtc/recovery.sh)는 `dtc-m3` 컨테이너 내부의 Unix 소켓을 사용한다. 복구 원인을 해소하고 실행부가 다시 연결된 후 진행한다.

| 작업 | 저장소 루트에서 실행할 명령 |
| --- | --- |
| 상태와 장애 원인 조회 | `bash scripts/docker/dtc/recovery.sh status` |
| 공통 장애 또는 재기동 후 복구 요청 | `bash scripts/docker/dtc/recovery.sh execute` |
| 확인한 축의 새 위치 수락 | `bash scripts/docker/dtc/recovery.sh accept-position <축ID> <ticket>` |

- `execute`는 비동기 요청이다. `status`에서 `reason`, `error`, `simulation_status`, `completed_step`을 확인한다. 실행부가 없거나 계산 중이면 복구를 시작하지 않는다.
- `state=positions`에서 `axes`에 표시된 축별 `before`와 `proposed`를 비교한다. 값은 위치 OD의 원시 단위다. 확인한 축에만 현재 응답의 `ticket`으로 수락 명령을 보낸다. 세션이나 모델이 바뀌면 다시 확인한다.
- 첫 위치 수락 후 공통 `START`를 요청한다. 축이 없는 구성은 초기화 확인 후 바로 요청한다. 보류한 축은 마지막 위치를 유지하고 `pending=true`, `feedback_valid=false`로 표시한다. 재생성된 축은 위치 수락과 새 Reset을 확인할 때까지 모델에 전달하는 Enable을 차단한다. 원래 OD는 변경하지 않는다.
- 공통 복구 후에는 `state=normal`과 `simulation_status=RUNNING`을 확인한다. 각 축의 `pending`, `feedback_valid`, `reset_required`를 별도로 확인한 뒤 축별 복구 절차를 진행한다.

## 구현 계획

| 단계 | 구현 범위 | 검증 |
| --- | --- | --- |
| 1 | 장애 검출 및 진단 통합 | WD 만료, 일시 지연, 공통 실행 실패, 개별 드라이브 Fault의 원인·영향·해제 구분 |
| 2 | 실행부 Wrapper의 운전 취소와 재실행 차단 | F-KR CMMT와 Copley PP 이동 중 단절, 유지된 Enable과 목표값, 새 Reset·준비·Enable·운전 순서 |
| 3 | 단순 단절 후 유지 모델 자동 복구 | 동일 모델 확인, 위치·Step·배율 유지, 새 세션의 축 Fault 유지와 Remote I/O 독립 복구 |
| 4 | DTC 로컬 복구 CLI 및 기존 제어 명령 연동 | 명시적 복구, 재생성·위치 수락과 보류, 중복·지연 응답, Docker 격리 통합 |
| 5 | Windows Motion Server와 Edge-ubuntu 시험 전용 회선 | 단방향·양방향 단절, 실행부 정지·종료, CPU 부하, PDO·SDO·WKC와 재개 절차 |

## 완료 기준

- [x] WD가 진행되는 동안 실행부가 보고한 `simulation_status = FAULT`와 `simulation_error_code`를 확인한다. 일시 지연, 지속적인 성능 미달, 개별 축의 Statusword Fault와 구분한다.
- [x] 격리 환경에서 양방향·단방향 패킷 단절, 계산 정지·실행부 강제 종료, 계산 예외, 지속 지연 및 재기동을 시험한다. 정상 EtherCAT 경로의 PDO·SDO와 WKC를 확인한다.
- [x] 통신 장애 시 SW B10·B12를 해제하고 마지막 관측값과 피드백 유효성을 구분한다. PP 이동 중 단절 후 기존 지령만으로 축이 움직이지 않는다. 새 Reset·준비 전이·Enable·새 명령을 확인한다.
- [x] PP 이동 중 통신 단절과 WD가 유효한 지속 지연을 각각 재현한다. 취소 후 밀린 Step이나 이전 목표가 실행되지 않고, 취소 미확인 시 재개가 차단되는지 확인한다. F-KR CMMT와 Copley에서 Enable만으로 이전 이동이 재개되지 않는지 검증한다.
- [x] 동일 모델을 유지한 단순 통신 단절 시험에서 Session ID가 바뀌어도 모델 구성·`simulation_id`·적용 배율이 유지되고 최종 완료 Step에서 계산을 이어가는지 확인한다. 재측정·재초기화 없이 `START` 완료와 `RUNNING` 확인 후 시계를 재개하고, 단절 시간과 미처리 목표를 따라잡지 않는지 검증한다.
- [x] 취소 후 현재 위치를 자동 수락해도 축 Fault가 유지되고 Remote I/O는 축 Reset과 독립적으로 복구되는지 확인한다. `simulation_id` 변경, 상태 불일치, 취소 미확인, 공통 실행 장애에서는 단순 재연결에 따른 자동 수락·재개를 차단한다.
- [x] 통신 복구, 개별 축 복구, 공통 실행 장애의 명시적 복구를 구분한다. 자동 재개 금지, I/O 복구와 OP 이탈의 조합, 지연 패킷 폐기를 검증한다.
- [x] 유지 모델은 `START`만, 재생성은 `INITIALIZE` 후 `START`를 사용한다. 응답 유실·중복·순서 역전에도 한 번만 복구하고, 실패·거부·이전 세션 응답 또는 `READY` 미확인 시 계산을 재개하지 않는다.
- [x] 지속 지연 후 명시적 복구로 모델을 유지하는 경우와 계산 예외·재기동으로 모델이 바뀐 경우를 구분한다. 위치 수락·보류, Step·배율, 명시적 `START`와 축별 운전 차단을 확인한다.
- [x] 5단계에서 Windows Motion Server와 전용 물리 회선을 연결해 단절·실행부 정지 및 종료·CPU 부하, PDO·SDO·WKC와 복구 후 새 운전 명령을 재검증한다.

## 검증 기록

[2026-12-22 1~4단계 자동·Docker 시험](../Validation/RF-032/2026-12-22-recovery.md)에서 자동 시험 155건과 격리된 Docker의 PDO 교환 2,739회를 확인했다. [5단계 Windows Motion Server 물리 회선 시험](../Validation/RF-032/2026-12-22-physical.md)에서 장애 6종과 복구 절차를 확인했다. 41,440주기 모두 WKC 9/9였다.
