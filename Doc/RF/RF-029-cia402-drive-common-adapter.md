# RF-029 — CiA 402 Drive 공통 어댑터 (CiA 402 Drive Common Adapter)

- 현재 상태: **완료**
- 상태 상세: M3 Phase 2 · 1~5단계 검증 완료 · Windows Motion Server TD-061 연동 · 2026-12-22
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

1~4단계 자동 시험과 5단계 Windows Motion Server 물리 연동을 완료했다. RF-031 적용 전이므로 시험 도구가 1배속 기준 누적 목표 Step을 제공했다.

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

- 로컬 Soft ESC의 `bash scripts/docker/build.sh`와 `bash scripts/docker/start.sh --build`는 [동일한 Dockerfile](../../docker/Dockerfile)에서 v2 두 모델을 빌드하고 시험한 파일을 그대로 패키징한다. `.env`의 모델 ID는 `f_kr_cmmt`를 유지한다. 외부 FMU 경로를 지정할 때도 해당 v2 파일이 필요하다. 3단계에서 별도 M3 Emulator의 프리셋과 Wrapper도 v2로 전환했다.
- [빌드 스크립트](../../scripts/models/build-f-kr-cmmt-fmus.py)는 두 버전의 출력물을 같은 `model_artifacts/`에 구분해 보관할 수 있도록 한다. v2를 빌드할 때 v1의 파일명·바이너리·빌드 이력을 보존한다.
- [소스 폴더](../../model_sources/motor_controller/f_kr_cmmt/)는 복제하지 않는다. `main`에서 v1을 유지보수하고 `feature/m3-external-model-runtime`에서 v2를 개발한다. 운영본 재현을 위해 v1 유지보수 기준 커밋(`4ffccfe`)을 Git 태그 `f-kr-cmmt-v1`으로 보존했다. 기존 `v1.0.0` 태그에는 이후 적용한 Fault 유지 및 Jog 속도 수정이 빠져 있다.
- [직선축 프리셋](../../emulator/model_presets/motor_controller/f_kr_cmmt/f_kr_cmmt_linear.json)과 [회전축 프리셋](../../emulator/model_presets/motor_controller/f_kr_cmmt/f_kr_cmmt_rotary.json)의 `fmu`를 해당 v2 파일명으로 변경했다. 프리셋 ID, 축 인스턴스 이름, DTC의 `.env`와 UDP 형식은 유지한다.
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

3단계에서 적용한 B7 유지 규칙은 [ADR-013](../Design/ADR-013-drive-model-interface.md)을 따른다. 유지 중 새 상승은 버리며 예약하지 않는다. High가 지속되어도 첫 ON 구간 종료 후 Low로 내린다. OFF는 실제 첫 Low 이미지부터 센다. 세션·모델 실행 세대 변경 또는 축 비활성화 후 Low를 확인해야 다시 요청할 수 있다.

## Homing 처리 — Motion Server TD-061 연계

[TD-010](../TD/TD-010-f-kr-homing-statusword.md)에서 직선·회전 FMU의 Homing 상태 생성을 수정했다. 최초 Homing과 재Homing의 정상 종료 기준은 같다. Start 송신 후 실제 적용 모드가 Homing(`0x6061=6`)인 유효한 피드백에서 B13=0, B12=1, B10=1일 때만 정상 종료다. [ADR-013의 상태표](../Design/ADR-013-drive-model-interface.md)를 따른다.

| 담당 | 적용할 동작 |
| --- | --- |
| F-KR 직선·회전 FMU | Homing 모드 진입 시 이전 B12를 초기화한다. CW B4 상승으로 한 번 시작한다. Homing에서 B12는 원점 획득, B13은 Homing 오류, B15는 참조 유효성을 나타낸다. PP의 B12 수락 동작은 유지한다. |
| DTC | 유효한 최신 상태를 지연 없이 전달한다. B15의 OFF 유지·ON 지연·전이 추적을 사용하지 않는다. CW B7 Fault Reset 정책은 유지한다. |
| Emulator·Omniverse | 최신 전체 Process Image를 교환한다. 모든 중간 Homing 상태를 전송하거나 Time Gear에 따라 Homing 시간을 별도로 보정하지 않는다. |
| Motion Server 연동 기준 | 정상 종료까지 B4=1을 유지한다. 종료 확인 후 Homing 모드에서 B4=0을 송신한 뒤 이전 모드로 복원하고 Mode Display를 확인한다. 오류·정지·취소 처리가 우선한다. 서버 변경은 Motion Server TD-061에서 관리한다. |

B15는 완료 판정에 포함하지 않는다. Copley의 고정 B15도 Homing 완료 근거로 사용할 수 없다. Copley의 지원 범위는 [RF-027](RF-027-fmu-runtime-emulator.md)을 유지한다.

## 3단계 호환성 판정

| 기능 | F-KR 직선·회전 v2 | Copley Drive Sim |
| --- | --- | --- |
| 입력 17개·출력 4개 | 공통 이름·타입·단위 직접 지원 | Wrapper에서 이름·단위·카운트 변환. 공통 항목 중 일부만 적용 |
| PP, Enable·Disable, Fault·Reset | 직접 지원. B7 유지 시간은 DTC에서 처리 | 기존 FMU 지원. Wrapper가 Disable 뒤 이전 PP의 재실행을 차단하고 새 시작을 기다림 |
| 속도와 가감속 | 독립 설정 | Wrapper가 프로파일 속도·가속도를 변환. 가속도와 감속도가 같아야 함 |
| PV·Jog·가상 Homing | 직접 지원. 4단계 Docker 및 5단계 단일 직선축 물리 연동 통과 | 미지원. 요청 시 해당 축 Fault. Wrapper가 B15를 1로 고정하며 Homing 완료 의미는 없음 |
| Halt·Quick Stop·한계·도달 설정 | 모델 동작 및 설정은 ADR-013 기준 | Halt는 Wrapper가 무시. Quick Stop 설정·소프트웨어 한계·속도 한계·도달 창은 공통 입력으로 설정할 수 없음 |
| CSP | 선택 기능. 이번 단계 확인 범위 밖 | 미지원 |
| B8 Moving·B7 유지 중 Fault 재발 동등성 | F-KR 코어 및 B7 유지 처리 개별 검증 | F-KR과의 동등성 미확인 |

Copley는 PP 중심의 제한적 호환 모델이다. 두 축 종류의 Interface Type은 모두 `0x0001`이다. Emulator는 프리셋과 FMU의 축 종류를 대조하지만, DTC 설정과 Emulator 프리셋이 서로 다른 축 종류를 지정했는지는 기존 UDP 요청만으로 검출할 수 없다. 구성 시 인스턴스별로 확인한다.

## 완료 기준

- [x] v1 유지보수 기준을 태그로 보존한다. v2 직선·회전 FMU 빌드 전후에 기존 v1 파일과 해시가 같고 운영 설정은 유지되는지 확인한다.
- [x] 두 축의 M3 프리셋이 v2를 선택하는지 확인한다. 입력 17개·출력 4개의 이름, 타입, 단위를 대조하고 v1 혼입·축 종류 불일치·파일 누락을 검출한다.
- [x] 직선·회전축의 입출력 타입·부호·단위, 축별 독립성, SDO/PDO 갱신과 기존 파라미터 의미를 검증한다.
- [x] Windows Motion Server에서 물리 EtherCAT을 통해 에뮬레이터의 단일 F-KR 축을 운전한다. PP 수락·도달, PV·Jog, 가상 Homing, 정지와 재시작 조건을 확인한다.
- [x] B7의 실제 상승·해제, High 유지 중 Fault 재발, IPC에서 놓친 요청의 수동 재시도를 확인한다. 자동 해제·자동 재전송 없이 Reset 후 준비 전이와 명시적 Enable을 검증한다. 배율별 회귀는 RF-031·033에서 반복한다.
- [x] 직선·회전 FMU에서 준비·진행·중단·성공과 PP 전환 시 B12의 역할을 검증한다. 오류와 원점 획득 후 목표 미도달을 포함한 모든 조합을 모의 피드백으로 대조한다. B13=1 또는 B12=1·B10=0에서 정상 복원하지 않는다.
- [x] 한 Step에 끝난 Homing과 여러 Step 중 최종 출력만 전달된 재Homing을 시험한다. 진행 상태와 B15 OFF가 보이지 않아도 정상 종료를 확인하고 B4 해제와 이전 모드 복원을 완료해야 한다. PDO·SDO의 Statusword는 동일해야 한다.
- [x] Start 반영을 지연하고 이전 완료 패킷을 기존 순번으로 다시 전달한다. 모드 재진입과 같은 모드에서 준비가 끝난 뒤 재요청하는 경로를 구분한다. 원점이 달라지는 시험에서 새 좌표가 적용되기 전에 이전 모드로 복원하지 않고, B4 High 유지 중 재시작하지 않아야 한다. 위치 비교는 시험 검증에만 사용한다.
- [x] 연속 Homing의 지원 범위를 확정했다. Motion Server가 활성 세션의 중복 요청을 거부하고, 이전 모드 복원과 정지 확인 후 새 요청을 처리하는 경로를 검증했다.
- [x] F-KR 두 v2 FMU의 회귀 결과와 Copley 호환성 표를 남긴다. CSP 확장은 이번 필수 범위에서 제외한다.

## 후속 호환성 검토

다른 Master가 모드 6을 유지하면서 직전 B4 해제가 모델에 반영되기 전에 Start를 다시 보내는 경우는 RF-029의 보장 범위에서 제외한다. [4단계 시험](../Validation/RF-029/2026-12-21-docker-drive.md)에서는 새 UDP 순번에도 직전 완료값이 남아 조기 종료가 재현됐다. 준비 상태를 확인한 뒤 다시 요청한 경우는 통과했다.

해당 Master를 지원할 때 B4 Low 이후의 준비 확인 조건을 별도 검토한다. DTC의 최신 유효 Statusword 전달 규칙은 유지하며 B15 지연이나 자동 재전송은 추가하지 않는다.

## 검증 기록

- [변경 전 F-KR FMU 확인 결과](../Validation/RF-029/2026-12-21-homing-baseline.md)에서 직선·회전축 모두 완료 시 B12 누락을 확인했다.
- [TD-010 검증 결과](../Validation/RF-029/2026-12-21-td-010-homing.md)에서 두 v2 FMU의 최초·재Homing과 PP 복귀를 확인했다. 시험 도구가 직접 모드를 변경했다. TD-061 처리 함수의 판정과 복원은 4단계에서 확인했다. 5단계에서 Windows 서버의 공개 API와 물리 회선으로 재검증했다.
- [TD-009 검증 결과](../Validation/RF-029/2026-12-21-td-009-fault-reset.md)에서 직선·회전축의 B7 상승 에지 처리와 Fault 재발 시 유지, 재활성화 후 이전 명령 취소를 확인했다. 두 v2 FMU에 입력명 3개, Homing 및 Fault Reset 수정을 모두 적용했다.
- [3단계 연동 시험](../Validation/RF-029/2026-12-21-drive-adapter.md)에서 Emulator의 v2 전용 바인딩, DTC 변환, 축별 B7 유지·누락·재시도, 최신 피드백과 Copley 제한 범위를 검증했다.
- [4단계 Docker 통합 시험](../Validation/RF-029/2026-12-21-docker-drive.md)에서 일반 운전, 중간 상태 누락, 120 ms Start 지연, 180 ms B4 해제 지연 후 PP·PV 복귀와 즉시 재Homing이 통과했다. 별도 시험에서 이전 모드를 Homing으로 직접 지정하고 직전 완료값이 남아 있는 동안 재요청하면 조기 완료가 재현됐다. TD-061의 공개 모드 설정은 Homing을 허용하지 않는다.
- [5단계 물리 연동 시험](../Validation/RF-029/2026-12-22-physical.md)에서 Windows Motion Server와 F-KR v2 직선 가상축 1대를 전용 EtherCAT 회선으로 연결했다. PP 수락 36건, PV·Jog, Stop·Disable, 재활성화와 Homing 79건의 이전 모드 복원을 확인했다. 진행 중 중복 Home 2건은 서버가 거부했다. 전체 77,624회 중 WKC `-1`이 한 번 발생해 다음 주기에 회복했다. 지연 시험과 기본 조건 재시험에서 반복되지 않았다.
