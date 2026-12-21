# TD-010 — F-KR CMMT FMU의 Homing Statusword 수정

- 상태: **완료**
- 완료일: 2026-12-21
- 등록일: 2026-12-21
- 대상: M3용 F-KR CMMT v2 직선축·회전축 FMU의 [공통 드라이브 코어](../../model_sources/motor_controller/f_kr_cmmt/drive.hpp)
- 연계: [RF-029](../RF/RF-029-cia402-drive-common-adapter.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md) · Motion Server TD-061

## 현상과 영향

기존 F-KR FMU는 PP의 Set-point Acknowledge에만 Statusword B12를 사용한다. Homing이 끝나도 B12가 0이므로 Motion Server TD-061의 종료 조건을 충족하지 못한다. 그 결과 B4 해제와 이전 모드 복원이 보류될 수 있다. 시작 전과 중단 직후에도 진행 중과 같은 비트 조합을 반환한다.

[기존 FMU 확인 결과](../Validation/RF-029/2026-12-21-homing-baseline.md)에서 두 축의 결과가 일치했다. 실제 적용 모드가 Homing(`0x6061=6`)일 때 세 비트는 B13·B12·B10 순서다.

| 상태 | 기존 SW | 기존 조합 | v2 목표 |
| --- | --- | --- | --- |
| 최초 시작 전 | `0x0027` | 000 | 001 |
| PP에서 Homing 재진입 후 시작 전 | `0x8027` | 000 | 001 |
| 진행 중 | `0x0127` | 000 | 000 |
| 진행 중 B4 해제에 따른 가상축 중단 | `0x0027` | 000 | 001 |
| 최초 Homing 및 재Homing 성공 | `0x8427` | 001 | 011 |

## 수정 계약

- 실제 모드가 6일 때 B13은 Homing Error, B12는 Homing attained, B10은 Target reached로 구성한다. 성공 조합은 `(SW & 0x3400) == 0x1400`이다. 위 시험과 같은 조건에서 기대하는 SW는 `0x9427`이며 다른 비트까지 고정하지 않는다.
- 모드 진입 시 이전 B12를 초기화한다. B4 상승에서 한 번 시작하고 High가 이어져도 재실행하지 않는다. 새 요청을 처리하는 동안 이전 완료값을 재사용하지 않는다. 정상 종료 결과는 Master가 B4를 해제하기 전까지 확인할 수 있어야 한다.
- 원점 획득 후 목표 미도달은 `010`, Homing 오류로 이동 중이면 `100`, 정지했으면 `101`이다. `11x`는 예약 조합이다. 오류·중단·취소를 성공으로 보고하지 않는다.
- B15는 원점 참조 유효성에만 사용한다. PP에서 B12의 수락 의미와 기존 가상 Homing 시간(모델 시간 0.1초)을 보존한다. DTC는 정상 운전에서 B15 유지·지연·중간 상태 합성 없이 최신 유효 피드백을 사용한다.
- 이 TD는 v2 모델의 상태 생성과 검증을 담당한다. [TD-009](TD-009-f-kr-fault-reset-rising-edge.md)는 B7 Fault Reset, Motion Server TD-061은 종료 판정과 이전 모드 복원, RF-029는 DTC와 양단의 통합 검증을 담당한다. 운영 v1 파일은 유지한다.

## 완료 조건

- [x] [코어 시험](../../tests/native/test_f_kr_drive.cpp)과 [FMU 회귀 시험](../../tests/integration/test_f_kr_fmu.py)에 직선·회전축의 시작 전·진행·중단·정상 종료를 추가한다. 오류 및 목표 미도달은 실제 모델에서 재현 가능한 범위를 명시하고 나머지는 모의 피드백으로 구분해 검증한다.
- [x] 최초 Homing과 좌표 이동 뒤 재Homing을 시험한다. B4 High 유지 중 중복 실행이 없고, PP 전환과 같은 모드 재시작에서 이전 B12가 새 완료나 PP Ack로 남지 않는지 확인한다.
- [x] v2 두 FMU를 재빌드하고, 2 ms씩 50 Step을 실행해 마지막 결과만 받아도 성공 조합과 새 원점이 확인되는지 검증한다. 단일 Step 완료 모의 시험 및 지연된 Start에 대한 조기 복원 검증은 RF-029에서 별도로 기록한다.
- [x] 변경 전후 SW와 시험한 FMU의 파일명·해시, 시험 결과를 RF-029 검증 기록에 연결한다.

## 검증 결과

[TD-010 직선·회전축 시험 기록](../Validation/RF-029/2026-12-21-td-010-homing.md)에 변경 전후의 Statusword, 실제 FMU와 코어 모의 조건의 구분, SHA-256과 재현 명령을 기록했다. 두 v2 모델 모두 완료 시 `0x9427`을 출력했다. B4를 해제하면 B12를 내리고 B15는 유지한다. 직선·회전축의 재Homing에서 50번째 출력만으로 완료 조합과 좌표 0을 확인했다.

TD-009의 B7 수정은 별도 진행한다. Motion Server TD-061과의 실제 복원, 지연된 Start 및 물리 통신은 RF-029의 통합 시험에 남겨 둔다.
