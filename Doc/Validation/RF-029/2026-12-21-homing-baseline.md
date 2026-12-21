# RF-029 — 기존 F-KR FMU의 Homing 상태 확인

- 검증 기록 · 2026-12-21 · DTC `3a7518d` · [RF-029](../../RF/RF-029-cia402-drive-common-adapter.md)
- 대상은 변경 전 직선·회전 FMU다. Motion Server TD-061은 확인 당시 `open`이었다. 수정 후 연동 시험은 별도로 수행한다.

## 조건

Edge-ubuntu에서 네트워크를 끈 일회성 Emulator 컨테이너에 기존 FMU를 읽기 전용으로 연결했다. 직선축 `FKrCmmtLinear-linux.fmu`(SHA-256 앞 12자리 `d30d01b7bd53`)와 회전축 `FKrCmmtRotary-linux.fmu`(`518fbc9ecbe9`)를 [기존 Wrapper](../../../src/fmu_runtime_emulator/wrappers/f_kr_cmmt/__init__.py)로 각각 실행했다. EtherCAT과 UDP를 거치지 않고 FMU 출력을 확인했다.

1. 모드 6에서 CW `0x0006 → 0x0007 → 0x000F`를 각 2 ms 한 Step씩 적용했다.
2. `0x001F`를 50 Step 유지한 뒤 `0x000F`로 내렸다. PP로 바꿨다가 모드 6으로 복귀해 같은 시험을 반복했다.
3. 모드 6을 유지한 채 다시 B4를 올리고 한 Step 뒤 내렸다. 중단 결과를 확인했다.

## 결과

두 FMU의 결과가 같았다. 세 비트는 왼쪽부터 B13·B12·B10 순서다. 목표 조합의 근거는 [ADR-013](../../Design/ADR-013-drive-model-interface.md)에 기록했다.

| 관측 시점 | 현재 SW | 현재 조합 | 목표 조합 |
| --- | --- | --- | --- |
| 최초 시작 준비 | `0x0027` | 000 | 001 |
| 최초·재Homing 진행 | `0x0127` | 000 | 000 |
| 최초·재Homing 정상 종료 | `0x8427` | 001 | 011 |
| PP에서 Homing 재진입, 시작 전 | `0x8027` | 000 | 001 |
| 진행 중 B4 해제 직후 | `0x0027` | 000 | 001 |

[기존 코어](../../../model_sources/motor_controller/f_kr_cmmt/drive.hpp)는 B12를 PP Ack에만 설정한다. Homing이 끝나도 `0x8427`은 TD-061 완료식에 맞지 않는다. 같은 조건에서 B12를 추가하면 `0x9427`이다. 판정에는 전체 워드 일치 대신 실제 Homing 모드 및 세 비트 마스크를 사용한다.

기존 FMU는 모델 시간 0.1초에 걸쳐 완료했다. 2 ms Step 50회의 최종 결과만 관측하는 경우와 한 Step에 완료하는 시험 모델은 구분한다. 오류 조합, 실제 전송 지연, 새 원점 적용과 이전 모드 복원은 이 시험으로 검증하지 않았다.
