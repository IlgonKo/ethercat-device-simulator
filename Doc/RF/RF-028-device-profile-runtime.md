# RF-028 — Device Profile Runtime

- 현재 상태: **예정**
- 상태 상세: M3 Phase 2 · 구현 미착수
- 등록일: 2026-12-21
- 선행 작업: [RF-026](RF-026-external-model-communication.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

기존 Functional Model Host의 장치 처리 책임을 Python Device Profile Runtime으로 옮기고 C++ EtherCAT Slave와의 프로세스 분리를 유지한다.

## 구현 범위

- Slave는 ESC·Mailbox·PDO/SDO 전송과 PDO 매핑 검증·저장을 유지한다. Python은 장치별 단일 OD, 파라미터 저장·복원, 채널 바인딩, 공통 어댑터, 진단과 외부 통신을 관리한다.
- 기존 축별·I/O별 IPC 요청을 같은 EtherCAT 주기의 전체 입력과 같은 완료 Step의 피드백으로 연결한다. 명령 결과는 빨라도 다음 주기에 반영하며 지연 중에는 직전 유효값을 유지한다.
- M3 경로에서 로컬 FMU 실행 의존성을 제거한다. 기존 v1.0 병행 지원 여부와 별개로 운영 이미지와 시험 이미지·Compose 프로젝트·설정·저장소를 분리한다.
- 외부 실행부 설정을 독립적인 DTC 환경 설정에 반영한다. 기존 로그 범주와 진단 체계를 재사용한다.

## 완료 기준

- [ ] 모의 실행부를 사용해 두 프로세스의 시작·종료, 전체 이미지의 일관된 교체와 지연 중 비차단 응답을 검증한다.
- [ ] 기존 동적 PDO 매핑, CPX 고정 PDO, 장치별 OD 독립성 및 저장·복원 회귀 시험을 통과한다.
- [ ] M3 이미지가 로컬 FMU 파일이나 Motion Server 설정 파일 없이 기동한다. 운영 컨테이너와 이름·물리 포트·저장 경로가 겹치지 않는다.

운전 모드별 변환은 RF-029·030, 배율 계산은 RF-031, 장애 상태 전이의 종합 검증은 RF-032에서 다룬다.

## 검증 기록

아직 검증하지 않았다. 실행 조건, 결과 및 남은 제약은 `Doc/Validation/RF-028/`에 남기고 이 문서에서 연결한다.
