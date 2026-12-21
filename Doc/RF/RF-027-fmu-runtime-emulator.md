# RF-027 — FMU Runtime Emulator

- 현재 상태: **예정**
- 상태 상세: M3 Phase 1 · 구현 미착수
- 등록일: 2026-12-21
- 선행 작업: [RF-026](RF-026-external-model-communication.md)
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

Edge-ubuntu에서 실제 Linux FMU를 실행해 Omniverse 없이 M3 통신·시간 제어·복구를 시험한다.

## 구현 범위

- 기존 [Fmi3Runner](../../src/functional_model/runtime/fmi/runner.py)와 FMPy를 활용한다. 독립 Docker 이미지와 실행·종료 스크립트, 모델 인스턴스 설정을 제공한다.
- RF-026의 실행부 역할로 세션을 수립하고 모델의 초기 출력을 먼저 보낸다. 입력 이미지 하나를 공통 경계에서 적용하고 2 ms 고정 Step으로 누적 목표까지 실행한다.
- 완료된 전체 출력과 누적 실행 시간, `simulation_id`·`simulation_status`·`simulation_error_code`를 반환한다. 실행부가 모델 재생성과 단순 재접속을 구분한다. DTC의 자동 측정과 수동 재실행 요청을 같은 절차로 처리해 결과를 반환하고, 운전 초기화 요청 시 시험 상태를 제거한다. 기동 또는 재생성만으로 측정하지 않는다. 배율과 목표는 DTC가 결정한다.
- 모델 장애, 지연과 재연결을 재현할 수 있는 시험 경로를 제공한다. 필수 전이·장애 대응은 RF-029·032의 양단 시험과 연결한다.

## 완료 기준

- [ ] Edge-ubuntu의 독립 컨테이너에서 모의 DTC와 첫 상태 및 실제 FMU 입출력을 교환한다. 시작과 종료를 반복해도 운영 설정·저장소에 영향이 없다.
- [ ] F-KR 직선·회전축, Copley, 복동 실린더, 아날로그 지연 모델을 지원 범위에서 실행한다. 중복 목표는 재실행하지 않고 건너뛴 목표까지 남은 횟수만 계산한다.
- [ ] 같은 완료 Step의 출력만 게시하고 실행 실적을 반환한다. 시험 후 재초기화하면 시험 입력·시간이 운전에 남지 않는다.

Windows 노트북의 Linux Docker에서 확인한 5개 FMU 단독 실행은 사전 근거다. 실제 ovFMI·USD·PhysX 연동과 최대 지원 배율은 RF-034에서 다시 검증한다.

## 검증 기록

아직 검증하지 않았다. 실행 조건, 결과 및 남은 제약은 `Doc/Validation/RF-027/`에 남기고 이 문서에서 연결한다.
