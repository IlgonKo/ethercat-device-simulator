# TD-009 — F-KR CMMT FMU의 Fault Reset을 B7 상승 에지로 변경

- **상태** 완료
- **완료일** 2026-12-21
- **등록일** 2026-12-18
- **연계 작업** [RF-029](../RF/RF-029-cia402-drive-common-adapter.md)에서 B7 전이 전달과 FMU의 상승 에지 처리를 함께 검증한다. FMU 코어 수정은 이 TD에서 관리한다.
- **대상** M3용 F-KR CMMT v2 직선축·회전축 FMU의 공통 드라이브 코어
- **관련 문서** [TD 목록](README.md) · [TD-003](TD-003-f-kr-fault-reset-latch.md) · [RF-022](../RF/RF-022-f-kr-cmmt-fmu.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md)

## 현상과 재현

[기존 코어](../../model_sources/motor_controller/f_kr_cmmt/drive.hpp)의 `Drive::transition()`은 매 계산에서 `cw & 0x80`을 검사했다. 이전 Controlword의 B7을 비교하지 않았다. [TD-003](TD-003-f-kr-fault-reset-latch.md)은 B7이 0일 때 Fault를 유지하는 결함을 수정했다. 이번 항목은 B7이 계속 1일 때 새 Fault까지 해제되는 문제를 다룬다.

Linux 코어 단독 시험에서 각 Step 직전에 Fault를 주입했다. 입력 B7을 `0, 1, 1, 1, 0, 1`로 주었을 때 관측한 상태와 수정 목표는 다음과 같다. 상태값은 `SW & 0x006F`다.

| B7 입력 | 0 | 1 | 1 | 1 | 0 | 1 |
| --- | --- | --- | --- | --- | --- | --- |
| 변경 전 코어 | 0x0008 | 0x0040 | 0x0040 | 0x0040 | 0x0008 | 0x0040 |
| 수정 후 v2 실측 | 0x0008 | 0x0040 | 0x0008 | 0x0008 | 0x0008 | 0x0040 |

## 처리 계약

- 축별로 이전에 관측한 B7을 기억한다. Fault에서 유효한 `0 → 1` 전이에 한 번만 Reset을 시도한다. 기동 시 이미 높은 입력을 새 사용자 요청으로 간주하지 않는다.
- B7 유지 중 재발한 Fault를 자동 해제하지 않는다. Reset에 실패하거나 Fault가 아닌 상태에서 발생한 에지를 이후 Fault에 재사용하지 않는다. B7이 0으로 내려간 뒤 새 상승 에지가 필요하다.
- Reset 성공 시 Switch On Disabled로 전이한다. 기존 준비 순서 `0x0006 → 0x0007`과 명시적 Enable `0x000F`를 유지한다. Reset으로 모델 실행 장애나 통신 장애를 해제하지 않는다.
- [ADR-013](../Design/ADR-013-drive-model-interface.md)의 Soft ESC 공통 어댑터는 신호 유지 시간을 담당한다. 이 TD는 FMU 내부에서 동일한 요청을 여러 번 실행하지 않도록 한다. 두 변경의 검증 결과를 구분한다.

## 완료 조건

- [x] [코어 시험](../../tests/native/test_f_kr_drive.cpp)에 이전 B7이 0인 경우와 1인 경우를 구분해 위 시퀀스, 첫 입력 High, Fault 전부터 유지된 High, 재시도 및 축별 독립성을 검증한다. 기존 단일 Step 시험도 선행 Low 조건을 명시한다.
- [x] 직선축·회전축 FMU를 재빌드하고 [FMU 회귀 시험](../../tests/integration/test_f_kr_fmu.py)으로 상태 전이 및 운전 모드 호환성을 검증한다. Fault 주입을 위한 공개 FMU 입력은 추가하지 않는다.
- [x] 100 ms 이상 유지된 B7에 대해 한 번만 Reset을 시도하고, 재발한 Fault는 새 상승 에지까지 유지함을 확인한다. Reset 성공 후 준비·Enable과 중단된 명령의 자동 재개 방지를 검증한다.

## 구현과 검증

각 v2 인스턴스는 이전 Step의 Controlword와 이전 표본의 유효 여부를 기억한다. 첫 High는 무시하고, Low를 관측한 뒤 Fault 상태에서 발생한 상승 에지에만 반응한다. Fault가 없거나 Reset을 이미 처리한 Step에서도 입력 이력을 갱신한다. 기존 v1의 레벨 판정은 유지했다.

[검증 기록](../Validation/RF-029/2026-12-21-td-009-fault-reset.md)에서 2 ms 간격으로 120 ms 동안 매번 Fault를 주입했을 때, B7 한 번의 상승에 따른 해제 횟수가 60회에서 1회로 바뀌었다. 두 모델의 실제 FMU를 재빌드했다. DTC의 100 ms ON·OFF 처리와 Motion Server의 물리 EtherCAT 연동은 RF-029에서 검증한다.
