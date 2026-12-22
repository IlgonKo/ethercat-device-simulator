# RF-030 — Modular Remote I/O 공통 어댑터 (Modular Remote I/O Common Adapter)

- 현재 상태: **완료**
- 상태 상세: M3 Phase 2 · 1~5단계 검증 완료 · Windows Motion Server 및 IO Control Panel 연동 · 2026-12-22
- 등록일: 2026-12-21
- 선행 작업: [RF-027](RF-027-fmu-runtime-emulator.md), [RF-028](RF-028-device-profile-runtime.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [RF-013](RF-013-virtual-io.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

기존 CPX-AP-I-EC station·모듈·채널 구성을 유지하면서 Remote I/O 동작 모델을 공통 외부 실행 경로에 연결한다.

## 구현 범위

- DI/DO/AI/AO, 모듈 배치에 따른 고정 PDO와 매핑·assignment 읽기 전용 정책을 유지한다. IO-Link와 실린더 모델 자체의 기능 확장은 제외한다.
- 복동 실린더의 전진·후진 DO와 양단 DI, 아날로그 지연의 Int16 AO·AI를 인스턴스별로 교환한다. 신호별 1:1 바인딩과 여러 station에 걸친 연결을 유지한다.
- 실제 EtherCAT 채널 매핑은 DTC에 둔다. 실행부가 모델 초기 조건과 내부 이력을 관리한다. 기존 8 ms 로컬 실행에서 M3 공통 2 ms Step으로 전환한다.
- OP를 벗어난 station의 출력은 DO OFF·AO 0으로 처리하고 계산은 계속한다. 복귀 후 새 유효 RxPDO를 기다린다. UDP 단절과 재연결은 RF-032의 별도 정책을 따른다.

## 구현 계획 — 2026-12-22 확정

| 단계 | 작업 | 확인 기준 |
| --- | --- | --- |
| 1 | DTC 설정 검증 | 모든 station의 바인딩을 모아 필수 입력 누락을 검출한다. 선택 출력 생략과 일반 채널은 허용하고 v1.0의 기존 설정 처리를 유지한다. |
| 2 | Modular Remote I/O 공통 어댑터 | DO·AO를 인스턴스 입력으로 묶고 DI·AI에 결과를 분배한다. 채널별 독립성과 부호 있는 Int16 원시값을 확인한다. |
| 3 | EtherCAT 상태 전이 | 한 station이 OP를 벗어나면 해당 DO·AO만 OFF/0으로 전환한다. 모델은 계속 계산하며 OP 복귀 후 첫 유효 RxPDO까지 이전 명령을 재사용하지 않는다. |
| 4 | Docker 자동 통합 시험 | CPX 2대에 실린더 2개와 아날로그 지연 2개를 교차 연결한다. 실제 FMU로 네 가지 DO 조합, 양단 센서, 아날로그 양·음·0, 지연과 OP 전이를 확인한다. |
| 5 | Windows Motion Server 물리 연동 | 전용 EtherCAT 회선에서 IO Control Panel로 실린더를 조작하고 `system/io/output_write`로 AO를 설정한다. DI·AI와 WKC를 확인한다. |

1~4단계는 자동 시험으로 진행한다. 4단계의 각 station은 슬롯 1에 DI 8점, 2에 DO 8점, 3에 AI 4점·AO 4점을 둔다. 모델 시간 16 ms 지연은 공통 2 ms Step 8회로 판정한다. 5단계는 Windows에서 IO Control Panel의 조작과 상태 확인을 자동화해 진행했다. 다축·Remote I/O 전체 혼합 검증은 [RF-033](RF-033-m3-ethercat-integration.md)에서 진행한다.

## 필수 모델 입력 검증 — 2026-12-22 방안 B 확정

**DTC는 기동 시 모든 CPX station의 바인딩을 인스턴스별로 합산한 뒤, 필수 입력이 하나라도 빠진 인스턴스가 있으면 설정 오류로 기동을 중단한다.** 입력과 출력의 방향은 동작 모델 기준이다.

| 동작 모델 | 필수 입력 | 선택 출력 |
| --- | --- | --- |
| 복동 실린더 | `extend`와 `retract`에 DO 각각 1점 | `extended`와 `retracted`에 DI 각각 최대 1점 |
| 아날로그 지연 | `command`에 AO 1점 | `feedback`에 AI 최대 1점 |

- `DEVICE_SIMULATOR_IO_<io_id>_BINDINGS`에서 한 번이라도 참조한 인스턴스가 검증 대상이다. DI·AI만 연결해도 그 모델의 필수 입력을 확인한다. 모델을 지정하지 않은 일반 CPX 채널과 DTC에서 참조하지 않는 외부 모델에는 적용하지 않는다.
- 같은 인스턴스의 필수 입력은 서로 다른 station에 연결할 수 있다. 예를 들어 `io0`에 `loader1.extend`, `io1`에 `loader1.retract`를 연결하면 두 센서를 모두 생략해도 유효하다. 다른 인스턴스의 신호로 누락된 입력을 충족할 수 없다. 채널과 신호의 1:1 규칙은 전체 구성에 적용한다.
- 설정 오류에는 인스턴스 이름과 누락된 필수 신호를 표시한다. 누락된 입력에 OFF/0을 채우거나 해당 모델만 계산 대기 상태로 두지 않는다. 기존 Soft ESC v1.0의 [RF-013](RF-013-virtual-io.md) 로컬 실행 정책은 유지한다.
- 정상 설정으로 기동한 뒤 station이 OP를 벗어나면 [ADR-012](../Design/ADR-012-external-model-interface.md)의 운전 정책을 적용한다. 해당 station의 DO·AO만 OFF/0으로 바꾸고 모델 계산은 계속한다. 이 검증을 위해 UDP 필드나 외부 실행부의 모델별 계산 제어를 추가하지 않는다.

## 완료 기준

- [x] 실린더의 DO 한쪽 누락, DI만 연결한 실린더, AI만 연결한 지연 모델은 DTC 기동 전에 거부하고 인스턴스 이름과 누락 신호를 확인한다.
- [x] 두 station에 분산한 필수 입력, 선택 출력 일부 또는 전체 생략, 모델이 연결되지 않은 일반 CPX 채널은 허용한다. 인스턴스별 누락과 station 간 중복 연결은 거부한다.
- [x] Windows Motion Server 및 IO Control Panel로 실린더 전진·후진과 센서를 확인한다. 패널에 없는 AO 조작은 Motion Server의 지원 경로나 자동 시험으로 검증한다.
- [x] 실린더 입력 네 조합과 아날로그 음수·0·양수의 전달, 지연 시간을 모델 시간으로 검증한다.
- [x] 복수 station에서 OP 이탈·복귀를 시험한다. 정상 station 출력과 미연결 채널의 기존 동작에 영향이 없고 모델 오류를 CPX 채널 오류로 합성하지 않는다.

## 검증 기록

[2026-12-22 — 1~4단계 자동 시험](../Validation/RF-030/2026-12-22-remote-io.md)을 통과했다. [DTC 채널 설정](../../dtc/remote-io.env.example)과 [Emulator 인스턴스 설정](../../emulator/remote-io.json)을 사용해 실린더 2개와 지연 모델 2개를 구동했다. DTC와 Emulator는 격리한 Docker 환경에서 실제 UDP로 통신했고 C++ Slave에는 소켓으로 EtherCAT 프레임을 전달했다. 재시험 명령은 `bash scripts/docker/dtc/test-io.sh`다.

[RF-031](RF-031-simulation-time-manager.md) 적용 전이므로 시험 코드가 초기화·시작 및 누적 목표 Step을 제공했다. 16 ms는 모델 시간이다. Windows 실회선에서 관측한 지연은 아래 시험에 기록했다.

[2026-12-22 — 5단계 물리 연동 시험](../Validation/RF-030/2026-12-22-physical.md)을 통과했다. Windows Motion Server의 최소 축 수 조건에 맞춰 정지 상태의 가상축 1개를 추가했다. 두 CPX에 연결된 실린더는 각각 21회 왕복했고, 교차 연결된 아날로그 변경 16건이 모두 일치했다. 서버에서 관찰한 26,499주기 모두 WKC 9/9였다.
