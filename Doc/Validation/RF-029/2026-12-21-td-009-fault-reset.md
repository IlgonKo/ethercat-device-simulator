# RF-029 — TD-009 F-KR CMMT v2 Fault Reset 검증

- 검증 기록 · 2026-12-21 · Edge-ubuntu · [TD-009](../../TD/TD-009-f-kr-fault-reset-rising-edge.md) · [RF-029](../../RF/RF-029-cia402-drive-common-adapter.md)
- 변경 전 기준은 `e356836`이다. 직선축과 회전축 모두 동일한 결과를 확인했다.

## B7 상승 에지와 재발

모델 시간 2 ms마다 계산 직전에 코어에 Fault를 주입했다. 아래 값은 상태 판정에 사용한 `Statusword & 0x006F`이다. `0x0008`은 Fault, `0x0040`은 Switch On Disabled다.

| 시험 | 변경 전 | 변경 후 |
| --- | --- | --- |
| 첫 입력이 High | `0040` | `0008` |
| B7 입력 순서 `0, 1, 1, 1, 0, 1` | `0008 0040 0040 0040 0008 0040` | `0008 0040 0008 0008 0008 0040` |
| Low 확인 후 120 ms 동안 B7을 High로 유지하고 60회 연속 Fault 주입 | 60회 해제 | 첫 상승에서 1회만 해제 |

[코어 시험](../../../tests/native/test_f_kr_drive.cpp)은 각 축에서 선행 B7 Low와 High를 구분해 각각 Controlword 65,536개를 검사했다. 다른 비트만 바뀌는 경우, Fault 이전에 발생한 상승, High 유지 중 재발, Low 이후 재시도, 두 인스턴스의 엇갈린 입력을 확인했다. v1 호환 빌드는 기존 레벨 판정을 유지했다.

PP·PV·Jog·Homing 중 Fault를 주입했다. Reset 및 Enable 비트를 함께 줘도 상태는 `0x0040`이었다. `0x0006 → 0x0007 → 0x000F`에 따라 준비·재활성화한 뒤 기존 지령을 60 Step 유지해도 위치·속도가 변하지 않았다. 새 운전 지령으로 다시 움직였다.

## FMU 회귀 시험

- Docker 빌더의 GCC 14.2.0과 FMPy 0.3.26으로 두 v2 FMU를 재빌드했다. 공개 입출력은 17개와 4개다. 두 모델의 `modelDescription.xml`은 TD-010 빌드와 각각 일치했다. 이전 버전의 v1 FMU와 빌드 기록도 그대로다.
- [공개 FMI 회귀 시험](../../../tests/integration/test_f_kr_fmu.py)에서 기동 High, 준비 순서, Disable 후 이전 PP 지령 재실행 방지, PV·Jog, Homing·재Homing, FMI 계산 오류 이후 B7 쓰기 거부를 확인했다.
- 공개 FMU에는 Fault 주입 입력이 없다. 별도 시험에서 두 FMU에 포함된 C++ 소스를 직접 컴파일하여 Fault를 주입했다. `fmi3Reset`으로 인스턴스를 초기화한 뒤에는 이전 Low 이력이 사라져 첫 High로 Fault를 해제하지 않았다.
- 네트워크를 끈 Emulator 컨테이너에서 실제 FMU들을 FMI 실행기로 직접 호출했다. 직선·회전축 모두 최초·재Homing 결과가 `0x9427`이고 새 좌표는 0이었다.

| `model_artifacts/` 파일 | SHA-256 |
| --- | --- |
| `FKrCmmtLinear-v2-linux.fmu` | `ca8d4c12bbcfa7723f1ecdd730a98b2bba68954778e4ab8c5df7c555b66a1e89` |
| `FKrCmmtRotary-v2-linux.fmu` | `1a8a6770eb69acb4666c9da14aaf9e6ea9d34b2ea35d7340e203b8fc5958c1fb` |

## Docker 회귀 결과

| 시험 | 결과 |
| --- | --- |
| CTest | 8개 통과 |
| Python 단위 시험 | 161개 통과, Linux에서 Windows PySOEM 전용 1개 생략 |
| F-KR FMU 및 Jog | 29개 통과. v2 Homing 3개와 v2 Reset 회귀 3개 포함 |
| I/O FMU 및 Copley | 각각 13개, 8개 통과 |

## 재현 방법과 범위

저장소 루트에서 지정된 빌더의 컴파일러와 Python 환경을 사용한다. 빌드 과정에서 직선·회전 코어 시험을 먼저 실행한다.

```bash
python scripts/models/build-f-kr-cmmt-fmus.py --model-version 2
PYTHONPATH=src:. python -m unittest -v \
  tests.integration.test_f_kr_fmu.FKrV2ResetTests \
  tests.integration.test_f_kr_fmu.FKrV2HomingTests
```

120 ms는 시험 입력의 모델 시간이다. DTC의 실제 경과 시간 기준 100 ms ON·OFF 유지, IPC·UDP를 통한 전달과 누락 시 수동 재시도, Motion Server와 물리 EtherCAT의 연동은 RF-029에서 따로 검증한다.
