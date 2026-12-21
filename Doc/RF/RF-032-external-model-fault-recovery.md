# RF-032 — 외부 모델 장애 처리 및 복구 (External Model Fault & Recovery)

- 현재 상태: **예정**
- 상태 상세: M3 Phase 3 · 구현 미착수
- 등록일: 2026-12-21
- 선행 작업: [RF-029](RF-029-cia402-drive-common-adapter.md), [RF-030](RF-030-remote-io-common-adapter.md), [RF-031](RF-031-simulation-time-manager.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md) · [ADR-008](../Design/ADR-008-diagnostic-fault.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

통신 장애, 정상적으로 계산된 장치 Fault, 공통 모델 실행 실패를 구분한다. 모델 응답을 잃어도 정상인 EtherCAT 경로를 유지하고 이전 축 운전의 자동 재개를 막는다.

## 구현 범위

- RF-026의 통신 상태와 RF-031의 성능 감시를 기존 진단·로그에 연결한다. 통신 WD 진행, 모델 계산 완료, 개별 명령 수락을 구분한다.
- 유효한 개별 Drive Fault는 해당 축에만 반영한다. 공통 Step 완료 불가 또는 지속적인 성능 미달은 동일 시계의 전체 가상장치에 Model Execution Fault로 반영한다. 부분 결과는 게시하지 않는다.
- 단절 시 DTC는 합성 Fault를 표시한다. 실행부는 FMU 또는 Wrapper를 통해 이전 운전을 취소하고 복구 전 재개를 차단한다. 모델 유지와 재생성을 구별해 위치·상태·시간 기준을 재확인한다.
- 통신 장애 중 DI·AI는 마지막 유효값을 유지한다. 단순 통신 복구 후 최신 유효 DO·AO를 반영한다. 전체 Model Execution Fault는 통신 복구나 개별 축 Reset만으로 해제하지 않는다.

## 완료 기준

- [ ] WD가 진행되는 동안 실행부가 보고한 `simulation_status = FAULT`와 `simulation_error_code`를 확인한다. 일시 지연, 지속적인 성능 미달, 개별 축의 Statusword Fault와 구분한다.
- [ ] 양방향·단방향 패킷 단절, 실행부 정지·강제 종료, 계산 예외, 지속 지연 및 재기동을 시험한다. 정상 EtherCAT 경로의 PDO·SDO와 WKC를 확인한다.
- [ ] 통신 장애 시 SW B10·B12를 해제하고 마지막 관측값과 피드백 유효성을 구분한다. PP 이동 중 단절 후 기존 지령만으로 축이 움직이지 않는다. 새 Reset·준비 전이·Enable·새 명령을 확인한다.
- [ ] 통신 복구, 개별 축 복구, 공통 실행 장애의 명시적 복구를 구분한다. 자동 재개 금지, I/O 복구와 OP 이탈의 조합, 지연 패킷 폐기를 검증한다.

## 검증 기록

아직 검증하지 않았다. 실행 조건, 결과 및 남은 제약은 `Doc/Validation/RF-032/`에 남기고 이 문서에서 연결한다.
