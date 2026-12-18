# ADR-012 — 외부 동작 모델 실행과 프로파일별 공통 어댑터

- **결정 상태** 채택 · 2026-12-18
- **적용 범위** M3 목표 구조 · 설계 합의, 구현 미착수
- **현행 제품** v1.0 계열은 로컬 Functional Model Host에서 FMU를 실행한다. M3의 구현·검증 상태는 [프로젝트 계획](../project-plan.md)에서 관리한다.

## 결정 요약

Soft ESC는 외부 시뮬레이션 환경에서 실행되는 동작 모델을 동일 EtherCAT 버스의 가상 장치로 제공한다. Soft ESC가 장치 프로파일별로 공통 어댑터를 하나씩 구현한다. 동작 모델은 프로파일에 맞는 공통 입출력 계약을 제공하며, 제조사별 차이는 모델 쪽 Wrapper가 처리한다. M3의 실행 환경은 Omniverse다.

공통 입출력 계약은 이 프로젝트에서 정의한다. EtherCAT Master에는 기존 CiA 402 Drive 및 EtherCAT Modular Device Profile 인터페이스를 유지한다. 외부 모델의 변수명, FMU 파일 구조 또는 Omniverse 내부 식별자를 Master의 장치 인터페이스에 추가하지 않는다.

## 배경

기존 F-KR CMMT는 PP 명령 수락·궤적 생성·위치 계산을 한 FMU에서 처리한다. CopleyDriveSim은 위치를 count로 표현하고 Profile Velocity와 Profile Acceleration을 변경 가능한 FMI 파라미터로 받는다. 두 모델 모두 FMI를 사용하지만 입력의 의미와 지원 기능이 다르다. 다른 팀의 CMMT FMU가 제공하는 기능은 산출물과 동작 시험으로 확인해야 한다.

모델별 차이를 Soft ESC에서 계속 처리하면 FMU를 교체할 때마다 장치 측 코드를 수정해야 한다. 특히 속도 입력만 받는 모델의 PP 궤적을 Soft ESC의 실시간 시계로 생성하면 Time Gear 적용 시 궤적과 모델의 시간이 어긋난다. 그래서 동작 계산과 그에 필요한 보완 로직을 같은 시뮬레이션 시간에서 실행한다.

## 논리 구조와 실행 위치

가상 장치는 EtherCAT Slave와 기능 모델(Functional Model)로 구성된다. 기능 모델은 장치 프로파일, 어댑터, 동작 모델(Behaviour Model)을 묶는 논리적 단위이며 M3에서는 두 실행 환경에 걸쳐 동작한다.

```text
Orchestrator ── 운전 지령 ──▶ Motion Server
                                  │
                           공통 EtherCAT 버스
                            ├─ 실제 드라이브 / I/O
                            └─ Soft ESC
                                ├─ EtherCAT Slave · Mailbox · PDO / SDO
                                ├─ 장치 프로파일 · 장치별 OD
                                ├─ 프로파일별 공통 어댑터
                                └─ 모델 통신
                                      ↕ 명령·설정 / 피드백·상태
Orchestrator ── Time Gear 설정·확인 ──▶ Omniverse
                                      ├─ Simulation Runtime · ovFMI
                                      ├─ 동작 모델 · 필요 시 Wrapper + FMU
                                      └─ USD / PhysX
```

| 영역 | 책임 |
| --- | --- |
| Soft ESC의 EtherCAT Slave | AL 상태, Mailbox, SDO/PDO, 축 PDO 매핑 및 저장, CPX의 모듈 구성에 따른 고정 매핑 |
| Soft ESC의 장치 프로파일 | 장치 Identity·ESI, 장치당 단일 논리 OD, 접근 규칙, 파라미터 저장·복원, 채널 구성 |
| Soft ESC의 공통 어댑터 | OD·채널과 공통 모델 신호 사이의 타입·단위·의미 변환, 지원 조건 확인, 반환값을 같은 장치에 반영 |
| Soft ESC의 모델 통신 | 모델 인스턴스별 입력 전달·결과 수신, 연결 상태와 피드백 유효성 확인, 통신 장애 처리 |
| Omniverse의 실행 환경 | FMU 생성·초기화·Step·Reset·종료, 시뮬레이션 시계 및 FMU와 PhysX의 진행 순서 관리 |
| 동작 모델과 Wrapper | 드라이브 운전 상태 머신, 명령 수락, 궤적 생성, 위치·속도, 도달·Fault 등 지원 동작을 계산하고 일관된 결과 제공 |
| Orchestrator | DT Only / Sync 결정, Pairing과 명령 분배, 공정 및 복구 정책, Time Gear 요청·적용 확인 |

### 프로파일별 공통 어댑터

- **CiA 402 Drive**는 어댑터 구현 하나를 재사용한다. 축마다 OD, 명령·피드백, 모델 인스턴스 연결과 상태를 독립적으로 유지한다. 동일 계약을 만족하는 새 모델은 설정과 연결 대상을 바꿔 사용할 수 있어야 한다.
- **Modular Remote I/O**는 별도 공통 I/O 어댑터를 둔다. 기존 station·모듈·채널과 모델 신호 간 바인딩을 유지한다. 한 station에 여러 모델이 연결되거나 한 모델이 여러 station의 채널을 사용할 수 있다. 개별 신호의 1:1 연결 원칙은 유지한다. 실린더는 DO/DI를 사용한다. 축의 상태 머신을 I/O에 요구하지 않는다.
- 프로파일과 제품별 장치 설명은 계속 구분한다. 동일한 모델 계약을 준수해도 새로운 제품의 Identity·ESI·제조사 OD까지 자동 지원되는 것은 아니다.

### 모델별 차이와 Wrapper

| 제공받은 모델 | 동작 모델 측 처리 |
| --- | --- |
| 공통 계약을 이미 충족하는 FMU | 직접 연결한다. F-KR CMMT는 계약 초안의 기준이며 최종 계약과의 일치 여부를 검증한다. |
| 변수명·단위·파라미터 적용 방식이 다른 FMU | Wrapper에서 변환한다. 예를 들어 Copley의 count 변환과 tunable parameter 적용을 이곳에서 처리한다. |
| 속도 입력으로 위치만 계산하는 FMU | 필요한 드라이브 상태 전이·PP 명령 처리·가감속 궤적·도달 판정을 Wrapper에서 보완해 외부에 하나의 드라이브 FMU 계약을 제공한다. |

동일 기능을 FMU와 Wrapper에서 중복 계산하지 않는다. Wrapper로 보완할 수 없는 기능은 지원 범위에서 명시한다. 미지원 기능을 성공으로 보고하거나 토크 등 계산하지 않은 물리량을 유효한 값으로 꾸미지 않는다. 외부 FMU를 실제로 묶는 방법은 배포 권한·재패키징 조건·실행 호환성을 확인한 뒤 정한다.

## 단일 축 PP에서의 책임 분담

1. Motion Server가 EtherCAT을 통해 목표 위치, 프로파일 속도·가감속과 Controlword를 전달한다. Soft ESC가 PDO·SDO로 구성된 장치 OD를 읽고 공통 모델 입력으로 변환한다.
2. 동작 모델이 명령 수락 조건과 New Set-point를 확인한다. 수락한 이동에 사용할 목표와 프로파일을 보관하고 시뮬레이션 시간에 따라 운동을 계산한다. OD 쓰기 성공과 드라이브의 이동 수락은 별도 사건이다.
3. 동작 모델이 수락·운전·도달·Fault 상태와 위치·속도를 반환한다. 공통 어댑터는 같은 축의 Statusword, Mode Display, Actual Position, Actual Velocity에 반영한다. Master가 기존 피드백 경로로 완료를 확인한다.
4. 연결이 끊기거나 모델이 멈추면 EtherCAT 통신 상태와 모델 피드백 유효성을 구분한다. 이전 세션의 결과를 새 피드백으로 적용하지 않는다. 복구 후 중단된 이동을 자동 재개하지 않는다.

## 운전 모드와 시간

- **DT Only**에서는 가상장치에, **Sync**에서는 실제·가상 장치 쌍에 동일한 논리 지령을 보낸다. 두 경우 모두 가상축은 독립적으로 동작한다. 실축 위치로 가상축 또는 기구 모델을 덮어쓰거나 Sync 전용 CSP 추종으로 전환하지 않는다.
- Soft ESC와 동작 모델에는 DT Only / Sync를 전달하지 않는다. PP와 같은 CiA 402 운전 모드는 기존 장치 지령에 포함한다.
- Orchestrator는 Omniverse에 직접 Time Gear를 요청하고 적용 결과를 확인한다. 실장비와 병렬 운전하는 Sync에서는 1배속 적용을 확인한다. 배율 변경 정책은 Orchestrator에서 관리한다. Soft ESC는 배율을 중계하거나 지령 속도·가속도를 배율로 보정하지 않는다.
- EtherCAT 주기, Heartbeat, Watchdog 및 모델 통신 Timeout은 실제 경과 시간을 따른다. Omniverse가 `g = Δt_sim / Δt_wall`에 맞춰 FMU, Wrapper 및 연결된 물리 계산의 시간을 조율한다. 3배속이면 실시간 10 ms 동안 모델 시간 30 ms를 진행하는 것이 목표다. EtherCAT 주기나 전체 Recipe 소요 시간에 같은 비율을 보장하지 않는다.
- 충돌 검출·해소와 실제 장비 Fault 표시 정보는 Orchestrator와 Omniverse가 교환한다. 실제 장비의 정지·복구 판단은 상위 제어 경로에 둔다.

## 기존 결정과의 관계

| 결정 | M3 적용 방식 |
| --- | --- |
| [ADR-001](ADR-001-system-architecture.md), [ADR-003](ADR-003-model-interface.md) | 가상 장치와 기능 모델의 구성은 유지한다. M3 외부 모델 경로에서는 로컬 Host의 FMU 직접 실행을 외부 실행으로 대체한다. |
| [ADR-007](ADR-007-cia402-profile-adapters.md) | 모델별 어댑터를 프로파일별 공통 구현으로 대체하고 제조사별 차이를 동작 모델 측으로 옮긴다. |
| [ADR-009](ADR-009-product-scope-and-boundaries.md) | Soft ESC는 독립 패키지로 유지한다. 외부 모델 통신을 제품 책임에 포함한다. M3에서 모델 계산을 받으려면 연결된 실행 환경이 필요하다. DT Demo 정책 및 특정 렌더러 제어는 외부 책임으로 유지한다. |
| [ADR-011](ADR-011-v1-maintenance-policy.md) | 이번 결정은 M3 설계에 적용한다. 기존 릴리즈의 유지보수 방침과 완료된 RF의 판정은 유지한다. |

현행 구현의 근거는 [RF-013](../RF/RF-013-virtual-io.md), [RF-014](../RF/RF-014-dynamic-pdo-mapping.md), [RF-015](../RF/RF-015-axis-model-semantics.md), [RF-017](../RF/RF-017-copley-fmu.md), [RF-018](../RF/RF-018-diagnostic-fault.md), [RF-022](../RF/RF-022-f-kr-cmmt-fmu.md)에 있다. M3의 상세 계약과 검증 순서는 [프로젝트 계획](../project-plan.md)을 따른다.
