# RF-034 — Omniverse 실환경 연동 검증 (Omniverse Runtime Integration & Validation)

- 현재 상태: **예정**
- 상태 상세: M3 Phase 4 · 구현 미착수
- 등록일: 2026-12-21
- 선행 작업: [RF-033](RF-033-m3-ethercat-integration.md)의 비교 기준과 [RF-035](RF-035-dtc-omniverse-extension.md)의 Extension이 준비되면 통합 검증한다. 대상 환경 확보 시 호환성 PoC는 선행·병행 가능
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [ADR-013](../Design/ADR-013-drive-model-interface.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

DTC 컨테이너와 Omniverse를 같은 PC에서 실행한다. DTC 제공 범용 Extension을 통해 기존 RF-026 UDP로 연결하고 실제 모델·기구와 함께 장치 계약과 시간·복구 동작을 검증한다.

## 선행 가능한 호환성 PoC

- 대상 OS·Kit/Isaac Sim·ovFMI 버전, FMU별 바이너리와 배포 조건을 확인한다. Linux용 산출물과 Windows 호스트의 호환성을 구분한다.
- F-KR의 UInt16·Int8·Int16, 실린더 Boolean, 아날로그 Int16 등 비실수형 신호의 전달 경로를 검증한다. [ovFMI Native Backend 제약](https://github.com/NVIDIA-Omniverse/ovfmi/blob/main/docs/native-runtime-poc.md)에 맞춰 대상 Backend 또는 Wrapper의 비트·부호·단위 보존 여부를 확인한다.
- 단일 축 초기화·2 ms Step·출력·Reset 및 USD 매핑을 확인한다. FMU와 PhysX의 계산 책임을 대조하고 외부 물리 상태와 Stage의 초기화도 확인한다.

## 완료 기준

- [ ] 대상 PC에서 DTC와 Extension의 UDP 양방향 통신을 확인하고, RF-033 결과를 기준으로 Emulator에서 실제 실행부로 접속 대상을 전환한다. DTC 공통 어댑터 변경 없이 실제 실행부에서 동일한 입력과 피드백의 의미를 확인한다.
- [ ] 단일 축 PP·Stop·Fault·Reset부터 다축·Remote I/O까지 결과를 비교한다. 통신 단절 후 기존 운전 취소, B7 상승·해제, 중간 상태 관측 없이 끝나는 재Homing과 이전 모드 복원을 실제 실행부에서도 확인한다.
- [ ] 실제 FMU·USD·PhysX 연동 및 렌더링 부하를 포함해 실제 환경의 최초 Benchmark를 수행한다. 이후 DTC 구성 변경에 따른 자동 측정과 동일 구성에서의 수동 재실행을 각각 확인한다. 지원 배율과 실효 배율, 복구 결과, 에뮬레이터와의 차이 및 제한 사항을 기록한다.

범용 Extension의 구현·배포는 RF-035에서 담당한다. Omniverse 프로젝트는 FMU·USD·기구 모델을 구성하고, DT Demo의 충돌 판단과 실축 제어는 각 담당 프로젝트에서 처리한다. RF-034는 실제 시스템의 통합 검증을 담당한다.

## 검증 기록

아직 검증하지 않았다. 실행 조건, 결과 및 남은 제약은 `Doc/Validation/RF-034/`에 남기고 이 문서에서 연결한다.
