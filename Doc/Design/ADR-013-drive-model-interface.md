# ADR-013 — CiA 402 Drive 동작 모델의 공통 입출력

- **결정 상태** 채택 · 2026-12-18 · 2026-12-21 Motion Server TD-061의 Homing 규칙 반영
- **적용 범위** M3 외부 실행용 Drive 모델 · [TD-010](../TD/TD-010-f-kr-homing-statusword.md) FMU 검증 완료 · [RF-029 3단계 연동 시험](../Validation/RF-029/2026-12-21-drive-adapter.md) 완료
- **통신 인터페이스** `interface_type = 0x0001` (CiA 402 Drive). 직선축과 회전축에 같은 코드를 사용한다. 전송 바이트는 Little Endian `01 00`이다.
- **관련 문서** [ADR-012 외부 실행 구조](ADR-012-external-model-interface.md) · [프로젝트 계획](../project-plan.md)

## 결정과 배경

DTC의 Device Profile Runtime에 있는 CiA 402 Drive 공통 어댑터와 Omniverse에서 실행하는 동작 모델 사이에 축당 **입력 17개와 출력 4개**를 정의한다. 방향은 동작 모델 기준이다. F-KR CMMT 직선축·회전축에 같은 변수명과 자료형을 적용한다. 이 계약은 DTC 프로젝트의 모델 호환 기준이며, 표의 OD는 현행 CMMT 장치와 연결할 때의 대응 관계다.

**Controlword와 Statusword는 각각 하나의 UInt16으로 전달한다(방안 A).** 드라이브 상태 전이, 명령 수락, 궤적 계산과 도달 판정을 동작 모델에서 함께 처리하기 위해서다. Enable, Fault, Moving 등의 비트를 별도 입출력 변수로 중복 정의하지 않는다.

- DTC는 장치별 단일 OD를 관리한다. 공통 어댑터가 OD 값을 모델 단위로 변환하고 `control_word`를 전달한다. 유효한 `status_word`와 나머지 피드백은 같은 축의 OD에 반영한다.
- 통신 장애 시 Omniverse 실행부가 FMU 또는 Wrapper를 통해 진행 중인 운전을 취소한다. DTC가 합성한 축 Fault만으로 모델을 정지시켰다고 판단하지 않는다. 복구 후 새 Reset·준비 전이·명시적 Enable·새 운전 명령 전까지 이전 궤적이나 남아 있는 입력으로 재개하지 않는다.
- 동작 모델이 적용 모드에 따라 Controlword를 해석하고 Statusword를 구성한다. 제조사별 변수·단위·비트 의미 차이와 부족한 동작은 모델 측 Wrapper가 보완한다. Wrapper와 FMU는 같은 시뮬레이션 시간을 사용한다.
- 모델 교체 시 Wrapper를 포함한 최종 동작을 기준으로 판단한다. DTC의 EtherCAT 인터페이스, PDO 매핑 및 파라미터 저장 책임은 유지한다.

## 필수 운전 모드

| 모드 | 모드 값 | 주요 입력과 동작 |
| --- | ---: | --- |
| PP | 1 | 새 위치 지령 수락 시 목표 위치와 프로파일을 확보하고 궤적과 도달을 계산 |
| PV | 3 | 부호 있는 목표 속도와 가감속에 따라 속도 운전 |
| Jog | -3 | Controlword로 방향과 Low·High를 선택. 운전 중 선택 전환은 현재 운전에 반영하고 속도 설정값 변경은 다음 Jog 시작부터 적용 |
| 가상 Homing | 6 | Controlword로 시작하고 현재 위치를 원점으로 설정한 뒤 완료와 참조 상태를 반환 |

CSP(8)는 선택 기능이다. Jog 모드 값, Moving과 Referenced의 비트 배치는 현행 CMMT 호환 규칙을 따른다. 요청 모드와 실제 적용 모드는 구분한다.

## 공통 입력 17개

단위는 직선축 / 회전축 순서다. OD의 원시값과 모델 물리량 사이의 변환은 공통 어댑터가 담당한다.

| 변수 | 자료형 | 관련 OD | 단위 | 의미 |
| --- | --- | --- | --- | --- |
| `control_word` | UInt16 | 0x6040 | — | 상태 전이, Fault Reset, 정지, 모드별 운전 명령 |
| `mode_request` | Int8 | 0x6060 | — | 요청 운전 모드 |
| `quick_stop_mode` | Int16 | 0x605A | — | Quick Stop 동작 방식. 기존 Option Code 값 유지 |
| `target_position` | Float64 | 0x607A | m / rad | 목표 위치 |
| `target_velocity` | Float64 | 0x60FF | m/s / rad/s | PV 목표 속도 |
| `profile_velocity` | Float64 | 0x6081 | m/s / rad/s | 프로파일 속도 |
| `profile_acceleration` | Float64 | 0x6083 | m/s² / rad/s² | 프로파일 가속도 |
| `profile_deceleration` | Float64 | 0x6084 | m/s² / rad/s² | 프로파일 감속도 |
| `quick_stop_deceleration` | Float64 | 0x6085 | m/s² / rad/s² | Quick Stop 감속도 |
| `software_position_limit_min` | Float64 | 0x607D:01 | m / rad | 소프트웨어 위치 하한 |
| `software_position_limit_max` | Float64 | 0x607D:02 | m / rad | 소프트웨어 위치 상한 |
| `positive_velocity_limit` | Float64 | 0x607F | m/s / rad/s | 양의 방향 속도 한계의 크기 |
| `negative_velocity_limit` | Float64 | 0x2183:0C | m/s / rad/s | 음의 방향 속도 한계의 크기 |
| `position_window` | Float64 | 0x6067 | m / rad | 목표 위치 허용 범위 |
| `position_window_time` | Float64 | 0x6068 | s | 허용 범위 유지 시간. 모델 시간 기준 |
| `jog_low_velocity` | Float64 | 0x2186:02 | m/s / rad/s | Jog Low 속도 |
| `jog_high_velocity` | Float64 | 0x2186:05 | m/s / rad/s | Jog High 속도 |

## 공통 출력 4개

| 변수 | 자료형 | 관련 OD | 단위 | 의미 |
| --- | --- | --- | --- | --- |
| `status_word` | UInt16 | 0x6041 | — | 드라이브 상태와 모드별 피드백 |
| `mode_display` | Int8 | 0x6061 | — | 실제 적용 운전 모드 |
| `actual_position` | Float64 | 0x6064 | m / rad | 현재 위치 |
| `actual_velocity` | Float64 | 0x606C | m/s / rad/s | 현재 속도 |

## Controlword와 Statusword의 공통 비트 정의

[기존 F-KR CMMT 코어](../../model_sources/motor_controller/f_kr_cmmt/drive.hpp)의 비트 해석과 상태 전이를 기준으로 한다. F-KR v2는 Homing의 B13·B12·B10 조합과 B7 Fault Reset 상승 에지를 적용했다. 비트 번호는 0부터 센다. 아래 CW는 `control_word`, SW는 `status_word`이며 모드별 비트는 `mode_display` 기준으로 해석한다. Jog, Moving, Referenced에는 CMMT 호환 규칙을 적용한다.

| 비트 | CW 입력 | SW 출력 |
| --- | --- | --- |
| B0 | Switch On | Ready to Switch On |
| B1 | Enable Voltage | Switched On |
| B2 | Quick Stop 요청 시 0 | Operation Enabled |
| B3 | Enable Operation | Fault |
| B4 | PP New Set-point · Jog 양의 방향 · Homing 시작 | Voltage Enabled. F-KR 기본 상태값에서는 항상 0 |
| B5 | Jog 음의 방향 | Quick Stop. Quick Stop Active에서 0 |
| B6 | 필수 모드에서 미사용 | Switch On Disabled |
| B7 | Fault Reset | Warning |
| B8 | Halt | Moving |
| B9 | 미사용 | Remote (선택) |
| B10 | 미사용 | 모드별 도달·완료 |
| B11 | Jog Low 선택 | Internal Limit Active |
| B12 | Jog High 선택 | PP에서 Set-point Acknowledge, Homing에서 Homing attained |
| B13 | 미사용 | Homing에서 Homing Error, 그 외 모드의 Following Error 등은 선택 기능 |
| B14 | 미사용 | 제조사 확장 (선택) |
| B15 | 미사용 | Referenced · 현재 원점 참조 유효성 |

- CW B4~B6의 PP·PV 동작은 현행 F-KR 범위에 한정한다. PP는 B4로 절대 위치 지령을 시작한다. B5·B6으로 이동 중 지령 교체나 상대 이동을 요청하는 동작은 제공하지 않는다. PV는 `target_velocity`를 사용한다.
- SW B8은 속도가 0이어도 PP 실행·도달 판정 대기, 속도 운전, Homing 또는 감속 중이면 1이다. 방향 반전 중 순간 속도 0도 이동 중으로 처리한다.
- SW B10은 PP에서 위치 도달, PV·Jog에서 운전 속도 도달을 뜻한다. 속도 도달 시 B8과 B10이 함께 1일 수 있다. Homing에서는 B13·B12·B10을 함께 해석한다.
- F-KR은 위치 한계 경고 시 SW B7과 B11을 함께 설정한다. 한계 제한만으로 Fault에 진입하지 않는다. 선택 비트는 필수 동작의 판정에 사용하지 않는다.

## 드라이브 상태 전이

SW의 기본 상태는 `status_word & 0x006F`로 판정한다. 예를 들어 `0x8027`은 원점 참조가 유효한 Operation Enabled다. SW B4를 Enable 완료 조건으로 요구하지 않는다.

| 현재 상태 | 전이 조건 | 다음 상태 | SW 기본값 |
| --- | --- | --- | --- |
| 생성·재생성 | 위치·속도 0, 원점 미완료 | Switch On Disabled | 0x0040 |
| Switch On Disabled | Shutdown | Ready to Switch On | 0x0021 |
| Ready to Switch On | Switch On | Switched On | 0x0023 |
| Switched On | Enable Operation | Operation Enabled | 0x0027 |
| Operation Enabled | Disable Operation | Switched On | 0x0023 |
| Switched On 또는 Operation Enabled | Shutdown | Ready to Switch On | 0x0021 |
| Operation Enabled | Quick Stop | Quick Stop Active | 0x0007 |
| Quick Stop Active | 옵션 2 감속 완료 | Switch On Disabled | 0x0040 |
| Quick Stop Active | 감속 중 Switch On 또는 Shutdown 수신 | 각각 Switched On 또는 Ready to Switch On | 0x0023 또는 0x0021 |
| Fault 이외 | Disable Voltage | Switch On Disabled | 0x0040 |
| 드라이브 Fault 발생 | 운전 취소, Fault 유지 | Fault | 0x0008 |
| Fault | 명시적 Fault Reset (CW B7 상승 에지) 성공 | Switch On Disabled | 0x0040 |

F-KR의 상태 명령 판정 순서는 다음과 같다. 각 마스크는 상태 전이에만 사용하며 모드별 명령은 원래 CW에서 해석한다.

1. F-KR v2는 Fault 상태에서 이전 Step의 CW B7이 0이고 이번 Step의 B7이 1일 때 한 번만 Reset을 시도한다. B7이 1인 동안 다른 상태 전이는 건너뛴다. 기동 시 첫 High와 Fault 발생 전의 상승은 Reset에 사용하지 않는다. High 유지 중 재발한 Fault는 새 상승 에지까지 유지한다. [TD-009 검증 기록](../Validation/RF-029/2026-12-21-td-009-fault-reset.md)에 v1과의 차이를 정리했다. B7이 0이면 Fault는 CW가 0이어도 유지된다. 모델 실행 장애나 통신 장애는 이 Reset의 대상에서 제외한다.
2. `(CW & 0x0087) == 0`을 Disable Voltage로 처리한다. Quick Stop Active에서는 이후 Switch On과 Shutdown만 상태 명령으로 받는다.
3. Operation Enabled에서 `(CW & 0x0086) == 0x0002`이면 Quick Stop에 진입한다. 정지 상태에서 요청하면 같은 Step에서 감속이 완료되어 중간 상태가 관측되지 않을 수 있다.
4. Shutdown은 `(CW & 0x0087) == 0x0006`, Switch On 또는 Disable Operation은 `(CW & 0x008F) == 0x0007`, Enable Operation은 `(CW & 0x008F) == 0x000F`로 판정한다. 표에 없는 일반 상태 명령은 현재 상태를 유지한다.

기동과 Fault Reset 후에는 **0x0006 → 0x0007 → 0x000F**의 단계별 명령이 필요하다. Reset 후에는 B7을 내린다. Switch On Disabled에서 0x000F만 반복하거나 EtherCAT이 OP에 진입해도 Enable되지 않는다. 재Enable만으로 중단된 명령을 재실행하지 않는다.

## 모드별 명령과 정지·재개

- **모드 전환** — 정지 중에만 적용한다. 이동·감속 중 변경 요청은 현재 동작을 유지하며 예약하지 않는다. 정지 후에도 요청이 유지되면 그때 적용한다. 같은 모드 반복 수신으로 초기화하지 않는다.
- **PP** — Enable·정지·원점 참조 유효 상태에서 B4가 0임을 확인한 후 새 0→1 전이를 수락한다. 위치 한계를 벗어난 목표는 거부한다. 수락하면 목표·속도·가감속·위치 한계를 확보하고 SW B12를 설정한다. CW B4를 내리면 Ack가 해제되고 이동은 계속된다. 이동 중 추가 요청은 예약하지 않으며 새 Ack를 만들지 않는다. 정지 후 새 시작 전이가 필요하다. 위치 윈도 안에서 정지하고 유지 시간을 채우면 SW B10을 설정한다.
- **PV·Jog** — 원점 참조 전에도 현재 좌표의 위치 한계 내에서 허용한다. PV는 부호 있는 속도 지령을 추종하고 목표 0에서 감속 정지한다. Jog는 B4·B5 중 하나만 켜야 운전한다. 둘 다 켜거나 끄면 감속 정지한다. Low·High를 함께 선택하면 High가 우선한다. 둘 다 미선택인 경우 F-KR은 기존 호환 속도(프로파일 속도와 방향별 속도 한계 중 양수 최솟값의 절반, 모두 0이면 0)를 사용한다. 반전 시 0까지 감속 후 반대 방향으로 가속한다.
- **위치 한계** — PV·Jog는 운전 시작 시 위치 한계를 확보한다. 한계 방향 운전을 차단하고 감속 정지한다. 중립을 거친 새 명령으로 반대 방향 복귀를 허용한다. 한계 해소와 유효한 새 운전으로 경고를 해제한다.
- **가상 Homing** — Enable·정지 중 CW B4의 0→1로 시작하고 정상 종료 확인까지 유지한다. F-KR은 모델 시간 0.1초 동안 처리한다. 진행 중 참조를 해제하며, 성공 시 현재 위치를 좌표 0으로 설정하고 B12·B10·B15를 설정한다. 완료한 참조는 위치가 보존되는 Disable·모드 변경·일반 축 Fault Reset 후에도 유지한다. 아래 표의 Homing 상태와 B15의 참조 유효성은 독립적으로 해석한다.
- **Stop·Halt** — 운전을 취소하고 감속 정지한 뒤 Enable을 유지한다. PP는 수락 시 확보한 감속도, PV·Jog는 정지 요청 시 감속도를 사용한다. Halt 해제만으로 재개하지 않는다. PP와 Homing은 새 시작 전이, PV는 속도 0, Jog는 방향 중립을 거친 새 운전 명령이 필요하다. 중단된 PP를 목표 도달로 보고하지 않는다.
- **Quick Stop·Disable** — Quick Stop은 `quick_stop_mode = 2`를 지원하며 일반 감속 중에도 요청 시점의 `quick_stop_deceleration`으로 전환한다. Disable은 운전을 즉시 취소하고 F-KR은 속도를 0으로 처리한다. 정지 시작 뒤 감속도 설정을 변경해도 진행 중인 감속에는 영향을 주지 않는다.

기준 구현과 회귀 근거는 [드라이브 코어 시험](../../tests/native/test_f_kr_drive.cpp), [FMU 동작 비교](../../tests/integration/test_f_kr_fmu.py), [Jog 속도 시험](../../tests/integration/test_jog_speed.py), [TD-003 Fault 유지](../TD/TD-003-f-kr-fault-reset-latch.md)에 있다.

## 공통 어댑터의 신호 처리

축별 최신 Process Image를 사용한다. 어댑터는 관측한 Fault Reset의 CW B7 상승·해제를 모델이 관측할 수 있도록 유지한다. Homing은 현재 유효한 상태를 전달한다. UDP 통신 모듈은 CiA 402를 해석하지 않는다.

### Fault Reset — Master에서 동작 모델로 전달하는 CW B7

[RF-028](../RF/RF-028-device-profile-runtime.md)의 최신값 교환에서는 Master가 보낸 모든 Reset 펄스의 전달을 보장하지 않는다. IPC 스냅샷 사이에 B7의 상승과 해제가 모두 지나가면 어댑터는 이를 검출할 수 없다. 이 경우 축은 Fault를 유지하며 DTC는 누락된 명령을 복원하거나 자동으로 재시도하지 않는다. 사용자는 축의 SW B3(Fault)와 원인을 확인하고, 복구 조건을 만족하면 Motion Server에서 Fault Reset을 수동으로 다시 요청한다.

1. 통신이 `ACTIVE`이고 복구 조건을 만족한 축에서 공통 어댑터가 관측한 B7의 `0 → 1`만 새 요청으로 처리한다. Master가 쓴 OD `0x6040`은 그대로 유지한다.
2. 모델로 보내는 `control_word`에서 B7만 최소 **100 ms ON**으로 유지한다. 다른 비트와 모드·목표값은 최신값을 사용한다. Fault 해제 피드백을 기다리며 연장하거나 실패 시 자동 재시도하지 않는다.
3. 이어서 모델 입력 B7을 최소 **100 ms OFF**로 유지한다. 재시도에는 Master의 새 상승 에지가 필요하다. 동일 High의 반복 수신은 새 요청이 아니다. 새 요청을 전달할 때도 OFF 구간을 확보한다.
4. 통신 장애 시 축별 유지 상태와 대기 요청을 폐기한다. 재연결 후 이미 올라가 있는 B7로 Reset하지 않는다. 복구 후 Low를 확인하고 새 상승 에지를 기다린다.

[RF-029 3단계](../RF/RF-029-cia402-drive-common-adapter.md)에서 적용한 세부 규칙은 다음과 같다.

- 세션이 ACTIVE이고 모델 운전이 시작된 뒤 활성 축에서 Low를 먼저 확인한다. 첫 High는 무시한다. 축이 비활성화되거나 통신·실행부 장애가 발생하거나 세션 또는 모델 실행 세대가 바뀌면 기존 유지 상태를 폐기한다.
- 유지 시간은 실제 단조 시계로 측정한다. Time Gear와 무관하다. 100 ms가 지난 첫 송신 이미지에서 Low로 바꾼 뒤 그 시점부터 100 ms를 다시 센다. IPC 간격이 길어져도 OFF 시간이 줄지 않는다.
- 두 유지 구간에 들어온 추가 상승은 예약하지 않는다. Master가 계속 High여도 ON을 연장하지 않는다. OFF 구간이 끝나고 새로 관측한 상승에서만 다시 시작한다. 실제 FMU의 관측 여부는 실행 주기와 통신 지연에 따라 달라질 수 있다.

### Homing — Motion Server TD-061 연계

아래 표는 [IEC 61800-7-201:2015 §11.4 표 120·121](https://www.elecenghub.com/NewSamples/AENOR/192178481/UNE-EN-61800-7-201-2016-2.pdf#page=1)의 Homing 모드 비트 정의를 따른다. 적용 모드 `0x6061=6`에서 최초 Homing과 재Homing에 같은 기준을 사용한다.

| SW B13 | SW B12 | SW B10 | 현재 상태 |
| --- | --- | --- | --- |
| 0 | 0 | 0 | 실행 중 |
| 0 | 0 | 1 | 미시작 또는 중단 |
| 0 | 1 | 0 | 원점 획득 후 목표 미도달 |
| 0 | 1 | 1 | 정상 종료 |
| 1 | 0 | 0 | Homing 오류, 이동 중 |
| 1 | 0 | 1 | Homing 오류, 정지 |
| 1 | 1 | X | 예약 조합, 정상 종료로 처리하지 않음 |

- **동작 모델**은 Homing 모드 진입 시 이전 명령의 B12를 초기화한다. B4 상승 에지에서 한 번만 시작하며 High 유지 중 재시작하지 않는다. 새 Homing이 완료되기 전에는 이전 완료 조합을 새 결과로 제공하지 않는다. 완료 결과는 B4가 유지되는 동안 확인할 수 있어야 한다. F-KR v2는 정상 종료 후 B4가 내려가면 B12를 해제하고 B15의 참조 유효성은 보존한다. PP의 B12 Ack와 Homing의 B12는 서로 전파하지 않는다.
- **DTC**는 정상 운전에서 최신 유효 Statusword를 그대로 OD `0x6041`에 반영한다. B15는 참조 유효성만 나타낸다. OFF 유지, ON 100 ms 지연, 전이 이력 및 상태 합성을 사용하지 않는다. PDO와 SDO는 같은 OD를 읽는다. 통신 장애 시에는 [ADR-012](ADR-012-external-model-interface.md)의 Fault 정책을 유지한다.
- **Emulator와 Omniverse**는 최신 유효 출력 이미지를 전달한다. 중간 Homing 상태의 개별 전송, B15 전이 보존, Time Gear에 따른 별도 Homing 시간 보정을 요구하지 않는다. 한 Step에 끝나는 모델과 여러 Step의 결과가 한 번에 전달되는 모델에 같은 규칙을 적용한다.
- **Motion Server의 목표 동작**은 Start 송신 후 유효한 Homing 피드백에서 `(SW & 0x3400) == 0x1400`을 확인하는 것이다. B15의 값과 변화 이력은 판정에서 제외한다. B4 해제 송신을 확인한 뒤 이전 모드로 복원하며 실제 Mode Display 복원 후 `complete`로 표시한다. Start 송신에 대한 API 성공과 운전 완료를 구분한다. 오류·Stop·Disable·Fault·제어권 상실 시 정지·취소 절차가 우선한다.

시작 확인만으로 모델의 지령 처리가 입증되지는 않는다. 시작 직전, B4 송신 직후, 모델이 새 지령을 처리한 뒤의 유효 상태를 비교한다. 같은 모드에서 다시 시작하거나 이전 출력이 지연된 경우에도 새 원점 적용 전에 조기 복원하지 않는지 검증한다. 기존 F-KR에서 진행 중 B4 하강은 취소로 처리한다. 실축에서의 취소는 B4 해제만으로 단정하지 않는다.

### 검증 근거와 한계

| 대상 | 확인 사항 |
| --- | --- |
| Motion Server Fault Reset | B7 High가 2 PDO 교환 동안 유지된다. 4 ms 주기에서는 약 8 ms, 8 ms 주기에서는 약 16 ms다. 스냅샷 간격이 길어지면 펄스를 놓칠 수 있다. 100 ms 유지 규칙은 어댑터가 상승을 관측한 뒤부터 적용한다. |
| Motion Server Homing | TD-061 적용 전에는 재Homing 시 B15 OFF 관측이 필요했다. 연계 시험은 TD-061을 반영한 서버에서 중간 상태 누락과 이전 완료값 지연을 구분한다. |
| PP | Master는 B12 Ack의 0 → 1 → 0을 확인한다. 어댑터가 Ack를 합성하지 않는다. |
| PV·Jog·Remote I/O | 유지되는 최신 지령을 사용한다. 중간 속도값, 순간 Jog 및 I/O 펄스의 전부를 보장하지 않는다. CSP의 중간 위치 전달은 이번 결정에서 제외한다. |

2026-12-21 변경 전 F-KR v1 코어 단독 시험에서 재Homing을 2 ms씩 50회 실행했을 때 중간 49회는 B15가 0이었고 시작과 종료 SW는 모두 `0x8427`이었다. 이전 판정 방식의 제약을 보여 주는 결과다. [기존 FMU 시험](../Validation/RF-029/2026-12-21-homing-baseline.md)에서도 정상 종료 시 B12가 0이었다. 별도 PP 시험에서는 계산을 중단한 뒤 같은 입력으로 10 Step을 더 실행하자 새 지령 없이 위치가 1.012 mm에서 2.112 mm로 진행했다. 이후 [TD-010 시험](../Validation/RF-029/2026-12-21-td-010-homing.md)에서는 v2의 재Homing 완료 시 `0x9427`을 확인했다. PP의 장애 복구는 별도 범위다. M3 통신 또는 Omniverse 통합 시험 결과로 간주하지 않는다.

B7 유지 시간은 관측 기회를 늘린다. Watchdog 정상이나 UDP 수신만으로 모델 계산 반영을 보장할 수 없다. 실제 연동에서 축별 B7 유지·재요청·단절을 검증한다. 모델 측 B7 상승 에지 처리는 [TD-009](../TD/TD-009-f-kr-fault-reset-rising-edge.md)에서 별도로 검증한다.

## 적용 범위와 영향

M3의 공통 어댑터와 Homing 상태 계약은 [RF-029](../RF/RF-029-cia402-drive-common-adapter.md), F-KR FMU의 B7 상승 에지 처리는 [TD-009](../TD/TD-009-f-kr-fault-reset-rising-edge.md)에서 관리한다. [RF-032](../RF/RF-032-external-model-fault-recovery.md)에서 장애 복구를, [RF-033](../RF/RF-033-m3-ethercat-integration.md)과 [RF-034](../RF/RF-034-omniverse-runtime-integration.md)에서 실행 환경별 동작을 검증한다.

- [F-KR CMMT의 기존 구현](../../model_sources/motor_controller/f_kr_cmmt/README.md)에서 `quick_stop_option` → `quick_stop_mode`, `position_min` → `software_position_limit_min`, `position_max` → `software_position_limit_max`로 변경했다. 기존 자료형과 OD 의미는 유지했다. 소프트웨어 위치 한계와 기구 한계를 구분한다.
- 직선·회전축 v2 FMU와 공통 어댑터의 바인딩을 검증했다. M3 Emulator는 v1 FMU와 호환되지 않는 축 프리셋을 거부한다.
- 토크 지령과 실제 토크·가속도·전류·추종 오차·오류 코드·모터 온도는 선택 확장 대상이다. 기구 한계, 외력 및 부하 토크 등 물리 연동은 별도 범위다.
- DT Only / Sync, Time Gear, Step 크기, EtherCAT 주기, 통신 감시 정보는 위 변수에 포함하지 않는다. 실행과 시간 관리, 전체 가상장치의 비동기 일괄 교환은 [ADR-012](ADR-012-external-model-interface.md)를 따른다. 최초 연결과 재연결에서 Omniverse가 현재 출력을 먼저 보낸다. DTC는 첫 유효 출력 확인 후 `ACTIVE`부터 유효한 주기 IPC 요청마다 축당 입력 17개를 다른 축 및 Remote I/O와 함께 한 이미지로 전달한다. 축당 출력 4개는 같은 Simulation Step의 전체 출력 이미지가 유효할 때 함께 갱신한다. DTC가 수락한 공통 배율에 따라 Omniverse에 누적 목표 Step을 전달한다. 목표·완료 Step과 실행 시간은 통신 양단에서 처리하며 FMU 입력·출력에는 추가하지 않는다.

관련 동작의 기존 근거는 [RF-015](../RF/RF-015-axis-model-semantics.md), [RF-022](../RF/RF-022-f-kr-cmmt-fmu.md), [TD-006](../TD/TD-006-jog-speed-od.md)에 있다.
