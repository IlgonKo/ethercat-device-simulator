# RF-035 — DTC 제공 Omniverse 범용 Extension

- 현재 상태: **예정**
- 상태 상세: M3 Phase 4 · 설계 방향 합의, 구현 미착수
- 등록일: 2026-12-23
- 선행 작업: [RF-026](RF-026-external-model-communication.md)~[RF-032](RF-032-external-model-fault-recovery.md)의 통신·장치·시간·복구 계약. [RF-033](RF-033-m3-ethercat-integration.md)과 병행 가능
- 관련 문서: [ADR-012](../Design/ADR-012-external-model-interface.md) · [RF-027](RF-027-fmu-runtime-emulator.md) · [RF-034](RF-034-omniverse-runtime-integration.md) · [M3 구현 계획](../project-plan.md) · [RF 목록](README.md)

## 목표

DTC 프로젝트가 Omniverse에서 실행할 범용 Extension을 개발·배포·유지보수한다. Omniverse 프로젝트에서는 Extension을 설치·활성화하고 FMU를 ovFMI에 통합해 표준 신호를 USD Attribute에 연결한다. 지원하는 장치의 인스턴스를 추가할 때마다 통신 코드나 Time Gear 처리 코드를 작성할 필요가 없어야 한다.

## 실행 위치와 책임

DTC와 Omniverse를 같은 PC의 독립 실행 환경으로 배치한다. 기존 RF-026 UDP Unicast와 두 통신 모듈의 역할을 유지한다.

```text
동일 PC
├─ DTC 컨테이너
│  └─ EtherCAT Slave ↔ IPC ↔ Device Profile Runtime
│                              └─ DTC 측 통신 모듈
│                                      ↕ UDP Unicast (RF-026)
└─ Omniverse 애플리케이션               │
   ├─ DTC 제공 Extension ───────────────┘
   │  ├─ 외부 실행부 측 통신 모듈
   │  └─ 실행 제어 및 USD 신호 연결
   └─ ovFMI · FMU / Wrapper · USD / PhysX
```

| 담당 | 범위 |
| --- | --- |
| DTC 독립 실행부 | EtherCAT 응답, 장치별 OD, CiA 402·Remote I/O 공통 어댑터, 배율 상한 및 적용 배율 관리, 누적 목표 Step 계산과 감시 |
| DTC 제공 Extension | 외부 실행부의 세션·Watchdog·제어 요청, 전체 입출력 이미지 교환, 모델 바인딩 확인, ovFMI 실행과 완료 결과 보고 |
| Omniverse 프로젝트 | FMU와 필요한 Wrapper 준비, USD Prim·Attribute 연결, 3D 기구·물리 모델 구성과 연동 |

Device Profile Runtime은 DTC 컨테이너에 유지한다. Extension에 장치 OD, EtherCAT 처리, 제조사별 운동 로직이나 DT Demo의 시퀀스·Pairing 정책을 복제하지 않는다. 공통 계약과 차이가 있는 FMU는 기존대로 모델 측 Wrapper에서 보완한다.

## 요구사항

1. [RF-027의 외부 실행부](RF-027-fmu-runtime-emulator.md)에서 검증한 통신 모듈과 실행 정책을 재사용한다. DTC 측 바이너리 규격, 메시지 종류와 상태 전이는 변경하지 않는다. 같은 PC에서도 컨테이너와 애플리케이션이 서로 도달 가능한 UDP 주소·포트를 사용한다.
2. 인스턴스 이름과 인터페이스 종류에 따라 요청한 모델 전체를 확인한다. 누락·중복·형식 불일치를 검출하고 원인을 표시한다. 장치별 코드에 Prim 경로를 고정하지 않는다. 입력과 출력의 방향·자료형·단위·비트 의미를 보존한다.
3. 현재 세션의 유효한 전체 입력을 사용한다. DTC가 정한 `target_step`까지 공통 2 ms Step을 실행하고 같은 Step의 전체 출력과 `completed_step`, 실행 시간·실행 환경 ID·상태·오류를 반환한다. 렌더링과 중복된 목표 수신으로 Step이 추가 실행되지 않도록 한다.
4. [RF-031](RF-031-simulation-time-manager.md)의 Benchmark와 운전 초기화, [RF-032](RF-032-external-model-fault-recovery.md)의 운전 취소·복구 정책을 유지한다. `BENCHMARK`, `INITIALIZE`, `START`를 재사용한다. 통신 재연결만으로 이전 운전을 재개하지 않는다.
5. 배포물에 지원 환경과 의존성, 설치·활성화·비활성화 방법, UDP 설정, 신호 매핑 예제 및 오류 확인 방법을 포함한다. Extension 종료나 응답 지연이 EtherCAT 프레임 처리를 막지 않아야 한다.

## 공식 API와의 연결 확인

[ovFMI 공개 API](https://github.com/NVIDIA-Omniverse/ovfmi/blob/main/docs/api.md)는 `FmiHost`에서 USD 속성 매핑 또는 `write()`로 입력을 적용하고, `step_sync(dt)`로 모델을 진행하고, `read()` 또는 Stage 반영으로 결과를 제공한다. 실제 앱이 사용하는 실행 인스턴스와 Step 호출 주체를 확인해 같은 모델을 두 번 생성하거나 진행하지 않도록 한다.

Isaac Sim을 사용할 경우 [ROS 2 Prim 서비스](https://docs.isaacsim.omniverse.nvidia.com/latest/ros2_tutorials/custom_interfaces/tutorial_ros2_prim_service.html)로 USD 속성을 읽고 쓰거나 [Simulation Control](https://docs.isaacsim.omniverse.nvidia.com/latest/ros2_tutorials/bridge_configuration/tutorial_ros2_simulation_control.html)로 시뮬레이션 프레임을 진행할 수 있다. 이 기능을 사용해도 속성 쓰기 성공이나 프레임 수만으로 FMU의 완료 Step을 판정할 수 없다. RF-035는 기존 UDP 계약을 유지하며 ROS 2 의존성을 추가하지 않는다.

## 완료 기준

- [ ] 대상 Omniverse 환경에 설치·활성화하고 종료·재활성화 후 세션을 다시 수립한다. 기존 DTC의 접속 설정만 바꿔 Emulator와 Extension을 각각 연결한다.
- [ ] 지원하는 가상축과 Remote I/O 모델에서 양방향 신호를 확인한다. 같은 종류의 인스턴스를 추가하거나 이름을 변경해도 구성과 매핑만으로 연결된다. 잘못된 매핑은 운전 전에 식별된다.
- [ ] 입력 반영부터 실제 FMU의 2 ms Step 및 일관된 출력 획득까지 추적한다. 목표 중복·건너뜀, 초기화·시작, 계산 실패, 단절·재연결에서 완료 Step과 반환 이미지의 일관성 및 이전 운전 재개 차단을 확인한다.
- [ ] 설치 안내와 예제, 지원하는 모델·자료형 및 제한 사항, 시험 결과를 기록한다.

## 검증 범위

RF-035는 Extension 배포와 외부 실행부 계약의 검증을 맡는다. 실제 EtherCAT·USD·PhysX·렌더링 부하를 포함한 시스템 인수 및 RF-033 결과와의 비교는 [RF-034](RF-034-omniverse-runtime-integration.md)에서 진행한다. 대상 환경의 ovFMI 자료형·Wrapper 호환성 확인은 두 작업에서 공유한다.
