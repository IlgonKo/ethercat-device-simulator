# RF-029 — CiA 402 Drive 공통 어댑터 (CiA 402 Drive Common Adapter)

- 현재 상태: **예정**
- 상태 상세: M3 Phase 2 · 구현 미착수
- 등록일: 2026-12-21
- 선행 작업: [RF-027](RF-027-fmu-runtime-emulator.md), [RF-028](RF-028-device-profile-runtime.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

제조사와 무관한 공통 어댑터 하나로 축별 OD와 외부 드라이브 동작 모델을 연결한다. 상태 전이·명령 수락·궤적 계산은 모델 또는 모델 측 Wrapper가 수행한다.

## 구현 범위

- [ADR-013](../Design/ADR-013-drive-model-interface.md)의 입력 17개·출력 4개를 적용한다. 직선·회전축의 물리 단위와 OD 원시값을 변환하고 Controlword와 Statusword는 각각 UInt16으로 보존한다.
- PP·PV·Jog·가상 Homing과 Stop·Disable·Fault Reset을 지원한다. CW B7 상승·해제와 재Homing SW B15 OFF→ON의 실제 관측을 보장한다. 통신 계층에 CiA 402 해석을 넣거나 관측하지 않은 상태를 합성하지 않는다.
- F-KR의 입력명 3개를 표준 계약에 맞추고 [TD-009](../TD/TD-009-f-kr-fault-reset-rising-edge.md)의 상승 에지 수정과 함께 직선·회전 FMU를 재빌드한다. TD의 상태와 시험 근거는 별도로 추적한다.
- Copley의 기존 지원 기능을 유지하면서 변수·단위·기능을 대조한다. 직접 지원, Wrapper 보완, 미지원, 미확인을 구분한다. 필수 기능을 검증하지 않은 모델은 완전 호환으로 표기하지 않는다.

## 완료 기준

- [ ] 직선·회전축의 입출력 타입·부호·단위, 축별 독립성, SDO/PDO 갱신과 기존 파라미터 의미를 검증한다.
- [ ] Windows Motion Server에서 물리 EtherCAT을 통해 에뮬레이터의 단일 F-KR 축을 운전한다. PP 수락·도달, PV·Jog, 가상 Homing, 정지와 재시작 조건을 확인한다.
- [ ] B7 High 유지 중 새 Fault를 자동 해제하지 않는다. 여러 Step을 묶어 처리해도 재Homing의 실제 B15 하강과 복귀를 Master가 관측한다. 배율별 회귀는 RF-031·033에서 반복한다.
- [ ] F-KR 두 FMU의 회귀 결과와 Copley 호환성 표를 남긴다. CSP 확장은 이번 필수 범위에서 제외한다.

## 검증 기록

아직 검증하지 않았다. 실행 조건, 결과 및 남은 제약은 `Doc/Validation/RF-029/`에 남기고 이 문서에서 연결한다.
