# RF-033 — M3 EtherCAT 시스템 통합 검증 (M3 EtherCAT System Integration)

- 현재 상태: **예정**
- 상태 상세: M3 Phase 4 · 구현 미착수
- 등록일: 2026-12-21
- 선행 작업: [RF-026](RF-026-external-model-communication.md)~[RF-032](RF-032-external-model-fault-recovery.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

실제 EtherCAT과 Edge-ubuntu의 FMU Runtime Emulator로 M3 전체 경로를 검증한다. Windows Motion Server에서 먼저 확인하고 Linux 이전 후 같은 조건으로 비교한다.

## 시험 범위

- 운영 DT Demo의 enp1s0와 M3 시험용 eno1을 분리한다. 시험 이미지·Compose 프로젝트·저장 경로·UDP 포트와 배선을 확인한다. 운영 병행 시 자원 간섭을 측정한다.
- 단일 F-KR 축부터 다축, CPX, 실제·가상 혼합 구성까지 확대한다. 최종 시나리오는 직선축 3개, CPX 및 Loader 2개다. 실장비 시험과 가상 전용 시험의 증적을 구분한다.
- 기존 축 운전·SDO·파라미터 복원·PDO 매핑·장치 초기화, Remote I/O, Fault Reset의 B7 전이, 중간 상태를 놓친 재Homing과 지연된 Start의 구분, Time Gear와 장애 복구를 회귀한다. 가감속은 가상 전용 구성에서 먼저 시험하고 Sync는 1배 기준으로 검증한다.

## 완료 기준

- [ ] Windows와 Linux 각각의 버전·구성·배선·시험 시간, 주기, WKC, IPC·UDP 지연, Step 진행량과 실효 배율을 기록하고 결과 차이를 설명한다.
- [ ] 혼합 운전에서 장치별 명령·피드백의 독립성, 공통 출력의 일관성, 정지·단절·재연결 후 자동 재개 방지를 확인한다.
- [ ] v1.0 대비 변경 영향과 운영 병행 영향을 검토하고 미해결 사항을 명시한다. 실제 Omniverse 인수는 RF-034에서 별도 판정한다.

기존 RF-012의 최종 장비 배포 인수와 RF-025의 전용 NIC 제거는 이 시험으로 완료 처리하지 않는다.

## 검증 기록

아직 검증하지 않았다. 실행 조건, 결과 및 남은 제약은 `Doc/Validation/RF-033/`에 남기고 이 문서에서 연결한다.
