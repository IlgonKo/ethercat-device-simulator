# RF-030 — Modular Remote I/O 공통 어댑터 (Modular Remote I/O Common Adapter)

- 현재 상태: **예정**
- 상태 상세: M3 Phase 2 · 구현 미착수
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

## 완료 기준

- [ ] Windows Motion Server 및 IO Control Panel로 실린더 전진·후진과 센서를 확인한다. 패널에 없는 AO 조작은 Motion Server의 지원 경로나 자동 시험으로 검증한다.
- [ ] 실린더 입력 네 조합과 아날로그 음수·0·양수의 전달, 지연 시간을 모델 시간으로 검증한다.
- [ ] 복수 station에서 OP 이탈·복귀를 시험한다. 정상 station 출력과 미연결 채널의 기존 동작에 영향이 없고 모델 오류를 CPX 채널 오류로 합성하지 않는다.

## 검증 기록

아직 검증하지 않았다. 실행 조건, 결과 및 남은 제약은 `Doc/Validation/RF-030/`에 남기고 이 문서에서 연결한다.
