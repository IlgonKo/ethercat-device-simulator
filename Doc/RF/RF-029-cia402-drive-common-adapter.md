# RF-029 — CiA 402 Drive 공통 어댑터 (CiA 402 Drive Common Adapter)

- 현재 상태: **진행 중**
- 상태 상세: M3 Phase 2 · 1~2단계 완료 · 3단계 Emulator Wrapper 및 DTC 공통 어댑터 연동 예정
- 등록일: 2026-12-21
- 선행 작업: [RF-027](RF-027-fmu-runtime-emulator.md), [RF-028](RF-028-device-profile-runtime.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

제조사와 무관한 공통 어댑터 하나로 축별 OD와 외부 드라이브 동작 모델을 연결한다. 상태 전이·명령 수락·궤적 계산은 모델 또는 모델 측 Wrapper가 수행한다.

## 구현 계획

| 단계 | 작업 | 확인 기준 |
| --- | --- | --- |
| 1 | v1 보존과 v2 빌드 분리 | v1 기준 태그, 기존 FMU·빌드 기록 해시, v2 출력 파일명 |
| 2 | 직선·회전축 코어 수정과 v2 빌드 | TD-010 Homing을 먼저 검증한 뒤 TD-009 B7을 적용한다. 입력명 3개 변경과 두 모델 회귀 시험을 포함한다. |
| 3 | Emulator Wrapper와 DTC 공통 어댑터 | 입력 17개·출력 4개, 단위 환산, B7 유지, Copley 제한적 호환 범위 |
| 4 | Docker 자동 통합 시험 | PP·PV·Jog·Homing·Stop·Fault Reset, 중간 상태 누락과 Start 지연 |
| 5 | Windows Motion Server와 물리 EtherCAT 시험 | 전용 `eno1`에서 TD-061 연계, 이전 모드 복원, WKC와 통신 안정성 |

1~4단계는 자동 시험으로 진행하고 5단계는 사용자와 함께 진행한다. RF-031 적용 전에는 시험 도구가 1배속 기준 누적 목표 Step을 제공한다.

## 구현 범위

- [ADR-013](../Design/ADR-013-drive-model-interface.md)의 입력 17개·출력 4개를 적용한다. 직선·회전축의 물리 단위와 OD 원시값을 변환하고 Controlword와 Statusword는 각각 UInt16으로 보존한다.
- PP·PV·Jog·가상 Homing과 Stop·Disable·Fault Reset을 지원한다. 공통 어댑터가 관측해 전달한 Fault Reset의 CW B7 상승·해제를 모델이 관측할 수 있도록 한다. IPC에서 놓친 Reset은 [RF-028](RF-028-device-profile-runtime.md)에 따라 사용자가 수동으로 재시도한다.
- Homing 모드의 Statusword는 F-KR FMU가 구성한다. DTC는 정상 운전 시 최신 유효 Statusword를 OD에 그대로 반영한다. 전송 형식과 장애 시 피드백 정책은 유지한다.
- F-KR의 입력명 3개를 표준 계약에 맞추고 [TD-009](../TD/TD-009-f-kr-fault-reset-rising-edge.md)의 상승 에지 수정과 함께 직선·회전 FMU를 재빌드한다. TD의 상태와 시험 근거는 별도로 추적한다.
- Copley의 기존 지원 기능을 유지하면서 변수·단위·기능을 대조한다. 직접 지원, Wrapper 보완, 미지원, 미확인을 구분한다. 필수 기능을 검증하지 않은 모델은 완전 호환으로 표기하지 않는다.

## F-KR CMMT FMU 버전 관리 — 파일명 구분

F-KR 모델의 입출력 계약과 동작이 바뀌므로 기존 모델을 v1, M3용 모델을 v2로 구분한다. 모델 버전은 DTC 제품 버전과 독립적으로 관리한다. 두 버전 모두 FMI 3.0 Co-Simulation을 사용한다.

| 용도 | 직선축 | 회전축 |
| --- | --- | --- |
| 기존 v1 운영 이미지 및 복구용 | `FKrCmmtLinear-linux.fmu` | `FKrCmmtRotary-linux.fmu` |
| 이 브랜치의 로컬 Soft ESC, 3단계 이후 M3 Emulator 및 향후 Omniverse | `FKrCmmtLinear-v2-linux.fmu` | `FKrCmmtRotary-v2-linux.fmu` |

- 로컬 Soft ESC의 `bash scripts/docker/build.sh`와 `bash scripts/docker/start.sh --build`는 [동일한 Dockerfile](../../docker/Dockerfile)에서 v2 두 모델을 빌드하고 시험한 파일을 그대로 패키징한다. `.env`의 모델 ID는 `f_kr_cmmt`를 유지한다. 외부 FMU 경로를 지정할 때도 해당 v2 파일이 필요하다. 별도 M3 Emulator의 프리셋·Wrapper 전환은 3단계에서 진행한다.
- [빌드 스크립트](../../scripts/models/build-f-kr-cmmt-fmus.py)는 두 버전의 출력물을 같은 `model_artifacts/`에 구분해 보관할 수 있도록 한다. v2를 빌드할 때 v1의 파일명·바이너리·빌드 이력을 보존한다.
- [소스 폴더](../../model_sources/motor_controller/f_kr_cmmt/)는 복제하지 않는다. `main`에서 v1을 유지보수하고 `feature/m3-external-model-runtime`에서 v2를 개발한다. 운영본 재현을 위해 v1 유지보수 기준 커밋(`4ffccfe`)을 Git 태그 `f-kr-cmmt-v1`으로 보존했다. 기존 `v1.0.0` 태그에는 이후 적용한 Fault 유지 및 Jog 속도 수정이 빠져 있다.
- [직선축 프리셋](../../emulator/model_presets/motor_controller/f_kr_cmmt/f_kr_cmmt_linear.json)과 [회전축 프리셋](../../emulator/model_presets/motor_controller/f_kr_cmmt/f_kr_cmmt_rotary.json)의 `fmu`를 해당 v2 파일명으로 변경한다. 프리셋 ID, 축 인스턴스 이름, DTC의 `.env`와 UDP 형식은 유지한다.
- [Emulator 설정 검증](../../src/fmu_runtime_emulator/configuration/__init__.py)과 [F-KR Wrapper](../../src/fmu_runtime_emulator/wrappers/f_kr_cmmt/)는 축 종류와 v2 입출력 계약을 확인한다. v2가 없거나 호환되지 않으면 해당 축과 원인을 표시하고 v1로 자동 대체하지 않는다.

| 변경 사항 | 기존 v1 | M3용 v2 |
| --- | --- | --- |
| Quick Stop 설정 | `quick_stop_option` | `quick_stop_mode` |
| 소프트웨어 위치 하한 | `position_min` | `software_position_limit_min` |
| 소프트웨어 위치 상한 | `position_max` | `software_position_limit_max` |
| Fault Reset | CW B7이 High인 Step마다 판정 | CW B7의 새 상승 에지에서 한 번만 판정 |
| Homing 성공 시 SW | B10·B15 설정, B12 미설정 | B13=0·B12=1·B10=1, B15는 참조 유효성 표시 |

입력명 세 개의 자료형·단위·OD 의미는 유지한다. 공통 입력 17개와 출력 4개도 그대로 사용한다.

## Fault Reset 처리 — TD-009 연계

- DTC는 [ADR-013](../Design/ADR-013-drive-model-interface.md)에 따라 실제 관측한 CW B7 상승에 대해 모델 입력의 B7만 실제 시간 기준 최소 100 ms ON, 이어서 최소 100 ms OFF로 유지한다. Master가 쓴 OD `0x6040`과 다른 비트의 갱신은 보존한다.
- 직선·회전 FMU는 축별로 새 상승 에지에서 한 번만 Reset을 시도한다. 기동·재연결 시 이미 High인 입력을 새 요청으로 취급하지 않으며, High 유지 중 재발한 Fault는 다음 상승 에지까지 유지한다. 통신·실행부 장애는 축 Reset으로 해제하지 않는다.
- IPC 사이에서 누락된 펄스는 복원하거나 자동 재전송하지 않는다. 사용자가 원인과 축 상태를 확인한 뒤 수동으로 다시 요청한다. 별도 명령 큐나 전달 확인 메시지를 추가하지 않는다.

## Homing 처리 — Motion Server TD-061 연계

[TD-010](../TD/TD-010-f-kr-homing-statusword.md)에서 직선·회전 FMU의 Homing 상태 생성을 수정한다. 최초 Homing과 재Homing의 정상 종료 기준은 같다. Start 송신 후 실제 적용 모드가 Homing(`0x6061=6`)인 유효한 피드백에서 B13=0, B12=1, B10=1일 때만 정상 종료다. [ADR-013의 상태표](../Design/ADR-013-drive-model-interface.md)를 따른다.

| 담당 | 적용할 동작 |
| --- | --- |
| F-KR 직선·회전 FMU | Homing 모드 진입 시 이전 B12를 초기화한다. CW B4 상승으로 한 번 시작한다. Homing에서 B12는 원점 획득, B13은 Homing 오류, B15는 참조 유효성을 나타낸다. PP의 B12 수락 동작은 유지한다. |
| DTC | 유효한 최신 상태를 지연 없이 전달한다. B15의 OFF 유지·ON 지연·전이 추적을 사용하지 않는다. CW B7 Fault Reset 정책은 유지한다. |
| Emulator·Omniverse | 최신 전체 Process Image를 교환한다. 모든 중간 Homing 상태를 전송하거나 Time Gear에 따라 Homing 시간을 별도로 보정하지 않는다. |
| Motion Server 연동 기준 | 정상 종료까지 B4=1을 유지한다. 종료 확인 후 Homing 모드에서 B4=0을 송신한 뒤 이전 모드로 복원하고 Mode Display를 확인한다. 오류·정지·취소 처리가 우선한다. 서버 변경은 Motion Server TD-061에서 관리한다. |

B15는 완료 판정에 포함하지 않는다. Copley의 고정 B15도 Homing 완료 근거로 사용할 수 없다. Copley의 지원 범위는 [RF-027](RF-027-fmu-runtime-emulator.md)을 유지한다.

## 완료 기준

- [x] v1 유지보수 기준을 태그로 보존한다. v2 직선·회전 FMU 빌드 전후에 기존 v1 파일과 해시가 같고 운영 설정은 유지되는지 확인한다.
- [ ] 두 축의 M3 프리셋이 v2를 선택하는지 확인한다. 입력 17개·출력 4개의 이름, 타입, 단위를 대조하고 v1 혼입·축 종류 불일치·파일 누락을 검출한다.
- [ ] 직선·회전축의 입출력 타입·부호·단위, 축별 독립성, SDO/PDO 갱신과 기존 파라미터 의미를 검증한다.
- [ ] Windows Motion Server에서 물리 EtherCAT을 통해 에뮬레이터의 단일 F-KR 축을 운전한다. PP 수락·도달, PV·Jog, 가상 Homing, 정지와 재시작 조건을 확인한다.
- [ ] B7의 실제 상승·해제, High 유지 중 Fault 재발, IPC에서 놓친 요청의 수동 재시도를 확인한다. 자동 해제·자동 재전송 없이 Reset 후 준비 전이와 명시적 Enable을 검증한다. 배율별 회귀는 RF-031·033에서 반복한다.
- [ ] 직선·회전 FMU에서 준비·진행·중단·성공과 PP 전환 시 B12의 역할을 검증한다. 오류와 원점 획득 후 목표 미도달을 포함한 모든 조합을 모의 피드백으로 대조한다. B13=1 또는 B12=1·B10=0에서 정상 복원하지 않는다.
- [ ] 한 Step에 끝난 Homing과 여러 Step 중 최종 출력만 전달된 재Homing을 시험한다. 진행 상태와 B15 OFF가 보이지 않아도 정상 종료를 확인하고 B4 해제와 이전 모드 복원을 완료해야 한다. PDO·SDO의 Statusword는 동일해야 한다.
- [ ] Start 반영을 지연하고 이전 완료값을 다시 전달한다. 모드 재진입과 같은 모드에서 재요청하는 경로를 구분한다. 원점이 달라지는 시험에서 새 좌표가 적용되기 전에 이전 모드로 복원하지 않고, B4 High 유지 중 재시작하지 않아야 한다. 위치 비교는 시험 검증에만 사용한다.
- [ ] F-KR 두 v2 FMU의 회귀 결과와 Copley 호환성 표를 남긴다. CSP 확장은 이번 필수 범위에서 제외한다.

## 검증 기록

- [변경 전 F-KR FMU 확인 결과](../Validation/RF-029/2026-12-21-homing-baseline.md)에서 직선·회전축 모두 완료 시 B12 누락을 확인했다.
- [TD-010 검증 결과](../Validation/RF-029/2026-12-21-td-010-homing.md)에서 두 v2 FMU의 최초·재Homing과 PP 복귀를 확인했다. 시험 도구가 직접 모드를 변경했다. TD-061 서버의 완료 판정과 복원은 4~5단계에서 확인한다.
- [TD-009 검증 결과](../Validation/RF-029/2026-12-21-td-009-fault-reset.md)에서 직선·회전축의 B7 상승 에지 처리와 Fault 재발 시 유지, 재활성화 후 이전 명령 취소를 확인했다. 두 v2 FMU에 입력명 3개, Homing 및 Fault Reset 수정을 모두 적용했다.
- 3단계에서 Emulator 프리셋과 Wrapper를 함께 변경한다. DTC 어댑터의 실제 시간 기준 100 ms ON·OFF 유지와 전송 경로의 누락·재시도는 통합 검증 범위다.
