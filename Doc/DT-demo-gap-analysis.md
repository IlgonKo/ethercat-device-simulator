# Device Twin Coupler(DTC) — DT Demo 요구 대조 및 남은 작업

- 기준일: **2026-11-26**
- 범위: DTC(M3) 및 Soft ESC(v1.0) 제품 기능·배포 준비만 다룬다. 전체 Demo 구현 계획은 외부 프로젝트 책임이다.
- 입력: [DT Demo 시스템 사양서](https://github.com/IlgonKo/DT-demo/blob/main/docs/specifications/DT_Demo_System_Specification.md), [Working Agreements](https://github.com/IlgonKo/DT-demo/blob/main/docs/agreements/DT_Demo_Working_Agreements.md)의 DT/Sync·X1/Y/Z·Loader·Edge #2 요구.
- 현행 상태: [RF 목록](RF/README.md), 우선순위: [프로젝트 계획](project-plan.md).

## M3 변경점 — 2026-12-23

M1·M2에서는 Soft ESC의 로컬 동작 모델이 가상 상태를 계산하고 Omniverse가 이를 추종한다. M3에서는 Omniverse가 동작 모델을 실행한다. DTC의 Device Profile Runtime(Python)이 결과를 장치별 OD에 반영하고 EtherCAT Slave(C++)가 이를 Master에 반환한다. 실축과 가상축은 Sync에서 동일한 논리 명령으로 독립 운전한다. DTC와 Omniverse는 같은 PC에서 독립적으로 실행하며 모델 주기 데이터를 UDP Unicast로 교환한다. DTC가 [RF-035 범용 Extension](RF/RF-035-dtc-omniverse-extension.md)을 제공한다. Omniverse 프로젝트에서는 Extension을 설치·활성화하고 FMU와 USD 속성·기구 모델을 연결한다. DTC는 모델 구성별 Benchmark로 최대 지원 배율을 정하고 초기 상태 복원 후 Orchestrator가 요청한 허용 배율로 누적 목표 Step을 계산한다. 상한 초과 요청은 거부한다. 운전 중 배율은 자동 변경하지 않으며 지속적인 성능 미달은 Model Execution Fault로 처리한다. Omniverse는 ovFMI로 공통 2 ms Communication Step을 실행하고 완료 지점과 실행 시간, 실행 환경 ID, 시뮬레이션 상태 및 오류 코드를 반환한다. 가상축과 가상 CPX의 전용 OD가 동일한 Time Gear 설정을 공유하므로 가상장치 한 곳에만 SDO로 요청한다. 실행 정보는 [RF-026](RF/RF-026-external-model-communication.md), 배율 적용은 [RF-031](RF/RF-031-simulation-time-manager.md)을 따른다.

M3에서는 Orchestrator가 운전 모드에 따른 배율 정책을 적용한다. Sync는 1배를 기준으로 검증하고 감속·가속은 가상장치에서 먼저 확인한다. Omniverse 실행부는 단절 후 이전 운전의 재개를 차단하고 필수 상태 전이의 관측을 보장한다. 공통 Step을 완료할 수 없으면 전체 모델 실행 장애로 처리한다. DTC는 자체 장치 구성을 비교해 최초 측정과 구성 변경 시에만 Benchmark를 자동 요청한다. 사용자는 동일 구성에서도 수동 재실행을 요청할 수 있다. 같은 구성으로 재연결·재기동·모델 재생성 시 기존의 유효한 상한을 재사용한다.

M3 검증은 [RF-033](RF/RF-033-m3-ethercat-integration.md)의 에뮬레이터 기반 EtherCAT 통합과 [RF-034](RF/RF-034-omniverse-runtime-integration.md)의 실제 Omniverse 연동으로 구분한다. 단독 FMU 실행이나 에뮬레이터 통과만으로 실제 Omniverse 연동 완료를 판정하지 않는다.

M3의 범위는 [ADR-012](Design/ADR-012-external-model-interface.md)와 [프로젝트 계획](project-plan.md)에 기록한다. 아래 비교와 검증 결과는 v1.0의 로컬 실행 구성에 적용한다.

## v1.0 요구 대비 기능

| Demo 요구 | Soft ESC 근거 | 남은 작업 |
| --- | --- | --- |
| X1/Y/Z 3직선축 | RF-015 정책·3축 물리 운전 완료, RF-022 F-KR 직선/회전 FMU 전환 완료 | 최종 장치 이름·버스 번호·단위·한계/프로파일 설정을 배포 구성으로 확정 |
| PP/PV/Jog/Homing/정지·Reset | F-KR 구현·자동 경계 시험·물리 통합 완료 | 기존 근거 재사용. 외부 API/Sequence 연계는 해당 프로젝트에서 확인 |
| Loader DO/DI | RF-013 CPX·실린더 FMU·채널 연결·혼합 동작·복구 완료 | 실제 Demo 모듈/채널 binding·스트로크·공급압/초기 조건 확정 |
| AI/AO | RF-013 signed Int16·아날로그 지연 FMU 자동 시험 완료 | 수동/물리 FMU 왕복은 사용자 결정으로 생략. Demo 필수 조건으로 추가하지 않음 |
| Parameter Pairing 지원 | RF-010 영구 저장, RF-014 PRE-OP 축 매핑 재설정·복원 완료 | 외부 Orchestrator/Motion Server가 비교·복사·Master 재구성 수행 |
| State Alignment 지원 | 일반 PP·IO 명령/피드백 제공 | 외부에서 정렬 순서/허용조건을 결정. 모델 상태 덮어쓰기 API 불필요 |
| 혼합 버스·모델 장애 | RF-005/018 및 RF-013/022 회귀 완료 | 최종 배포 환경의 변경 영향만 확인 |
| Edge #2 독립 실행 | RF-012 다단계 Docker 빌드·배포 도구·현재 벤치 검증 완료 | 실제 새 PC/OS 배포·재부팅 복원·최종 3축+IO 구성 확인 |

RF-015·022는 완료다. 세부 한계/중복 요청/Fault 중 취소는 자동 시험 근거로 인정하며 물리 전수 반복을 추가하지 않는다. RF-022의 WKC 정상 관측은 RT 보증이나 모든 프레임 무손실 보증이 아니다.

## v1.0 이후 작업 경계

현재 기능을 Soft ESC v1.0.0으로 릴리즈한다. DT Demo 완료 전에는 버그/기구현 기능 미비점의 TD 보완만 진행하고 신규 RF 구현은 중단한다. [릴리즈 기록](Releases/v1.0.0.md), [ADR-011](Design/ADR-011-v1-maintenance-policy.md)을 따른다.

- RF-012: 최종 Demo 설정·새 Edge 배포 검증은 Demo 사양 장비 설정 때 함께 수행한다.
- RF-021: DT Demo 이후 진행한다. 현재 실린더 FMU로 Demo를 진행한다.
- RF-019/020: v1.0/DT Demo 범위 외. 장기 구상으로 보존하되 지금 구현하지 않는다.
- 기존 F-KR/Copley/IO 지원 계약을 확대하지 않는다. 외부 통합에서 확인된 기존 기능 결함만 TD로 보완한다.

## v1.0에서 외부 프로젝트에 남는 항목

DT 모드의 가상 대상 선택, Sync의 실제/가상 동일 논리 지령, Pairing·State Alignment·Sequence·ROS2/Omniverse 표시는 Orchestrator 등 외부 구현이다. 가상 동작은 Soft ESC 측 모델이 계산하고 Omniverse는 가상 상태를 추종한다. 같은 명령을 보낸다는 것이 주기 동시성/상태 완전 일치를 보장하지 않는다.

Loader Timeout·상충 명령·인터록은 상위 애플리케이션 책임이다. 모델 실행 오류는 내부 진단에 유지하고 CPX 자체 장치 오류로 변환하지 않는다. 별도 ROS2 Bridge/External Follow/상태 덮어쓰기 기능은 Soft ESC에 추가하지 않는다.

이 문서는 2026-11-25 분석의 RF-013 미구현·RF-015 진행 중 표현을 현재 검증 결과로 대체한다. 실제 Demo 전체 통합 완료나 새 PC 배포 완료를 선언하지 않는다.
