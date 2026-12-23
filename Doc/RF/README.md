# RF 항목 목록

## M3 진행 현황 — 2026-12-23

M3부터 제품명은 **Device Twin Coupler(DTC)**다. Soft ESC v1.0의 기존 RF 번호와 릴리즈 이력은 보존한다.

[RF-026](RF-026-external-model-communication.md)~[RF-035](RF-035-dtc-omniverse-extension.md) 10건 중 RF-026~032 7건을 **완료**했다. RF-033~035는 **예정**이다. RF-033의 에뮬레이터 시험과 RF-035의 범용 Extension 개발은 병행할 수 있다. 두 결과를 RF-034에서 통합 검증한다.

[RF-032 1~4단계](../Validation/RF-032/2026-12-22-recovery.md)와 [5단계 물리 회선 시험](../Validation/RF-032/2026-12-22-physical.md)을 통과했다. [공통 시계와 배율 제어 1~4단계](../Validation/RF-031/2026-12-22-time-gear.md)와 [5단계 물리 회선 시험](../Validation/RF-031/2026-12-22-physical.md)을 마쳤다. [RF-030 물리 연동 시험](../Validation/RF-030/2026-12-22-physical.md)에서 CPX 2대의 실린더와 아날로그 신호 교환을 검증했다. [RF-029 물리 연동 시험](../Validation/RF-029/2026-12-22-physical.md)에서 Windows Motion Server와 외부 직선 가상축의 운전을 확인했다. [RF-028](RF-028-device-profile-runtime.md)의 [물리 통신 비교](../Validation/RF-028/2026-12-21-physical.md)를 바탕으로 IPC 기본 주기를 2 ms로 확정했다. [M3 구현 계획](../project-plan.md)에서 선행 작업과 검증 순서를 확인한다. 설계 기준은 [ADR-012](../Design/ADR-012-external-model-interface.md)와 [ADR-013](../Design/ADR-013-drive-model-interface.md)이다.

총 36건 중 제품 범위는 **32건(완료 23 / 진행 중 0 / 보류 6 / 예정 3)**이며 외부 구상 이력은 4건이다. M3는 별도 개발 브랜치에서 계획하며 v1.0 유지보수 방침과 기존 보류 항목은 유지한다.

## v1.0 유지보수 방침 — 2026-11-26

현재 구현을 **Soft ESC v1.0.0**으로 릴리즈한다. **DT Demo 완료 전 신규 RF 구현은 진행하지 않는다.** 버그와 기구현 기능의 미비점은 TD로만 보완한다. RF-021은 Demo 이후, RF-019/020은 v1.0/Demo 범위 밖이며 장기 구상만 보존한다. RF-012 배포 검증은 Demo 장비 설정 시 함께 진행한다. [릴리즈 기록](../Releases/v1.0.0.md), [ADR-011](../Design/ADR-011-v1-maintenance-policy.md).

## 2026-11-30 사용자 승인 예외

[RF-023](RF-023-runtime-logging.md) 로그 개선은 사용자 명시 요청으로 등록·구현 완료했다. 2026-11-30 당시 총 24개 항목 중 제품 범위 20개(완료 16 / 보류 4), 외부 구상 이력 4개다. 다른 신규 RF 보류 방침은 유지한다.

## 2026-12-10 후속 개선 등록

[RF-024](RF-024-axis-velocity-resolution.md): 직선 가상축의 속도 지령·피드백 분해능을 1 mm/s에서 0.01 mm/s로 개선하는 요구를 등록했다. **보류 / 구현 미착수**이며 기존 신규 RF 구현 보류 방침을 유지한다. 2026-12-10 당시 총 25개 요구 항목 중 제품 범위 21개(완료 16 / 보류 5), 외부 구상 이력 4개다.

## 2026-12-11 장기 과제 등록

[RF-025](RF-025-remove-dedicated-nic-requirement.md): **Soft ESC구현에 전용 NIC필요 제약 조건 제거**를 장기 과제로 등록했다. 실제·가상 장비의 동일 EtherCAT 버스 구성을 유지하는 것이 목표이며, 구체적인 구현 방식은 추후 결정한다. **보류 / 구현 미착수**. 2026-12-11 당시 총 26개 요구 항목 중 제품 범위 22개(완료 16 / 보류 6), 외부 구상 이력 4개다.

## 현재 상태 요약

설계 결정은 [ADR 목록](../Design/README.md), 전체 작업 순서는 [프로젝트 계획](../project-plan.md)을 따른다.

제품 작업 상태: **예정 / 진행 중 / 보류 / 완료**. **범위 외**는 외부 구상 참고 이력이며 제품 미완료 작업으로 집계하지 않는다. 완료는 각 RF에 명시한 합의 범위를 기준으로 하며 후속 항목의 완료를 의미하지 않는다. 개별 문서의 제목 바로 아래에 현재 상태와 상세 범위를 표시한다. 날짜별 계측 보고서는 요구사항 상태 대신 **검증 기록**으로 표시하고 상위 RF로 연결한다.

| RF | 내용 | 현재 상태 |
| --- | --- | --- |
| [RF-001](RF-001-linux-kickcat.md) | Linux KickCAT 빌드 및 기본 Slave 실행 | **완료** |
| [RF-002-1](RF-002-1-sdo-diagnostic.md) | SDO 읽기·쓰기 및 복원 검증 | **완료** |
| [RF-002](RF-002-windows-pdo-diagnostic.md) | Windows PySOEM 물리 PDO 통신 검증 | **완료** |
| [RF-003](RF-003-cmmt-model-integration.md) | VirtualOdBridge 및 CMMT 가상 서보 모델 연결 | **완료** |
| [RF-004](RF-004-motion-server-axis-panel.md) | Motion Server 및 Axis Panel 통합 테스트 | **완료** |
| [RF-005](RF-005-mixed-bus-feasibility.md) | 혼합 EtherCAT 버스 및 기존 서버 호환성 검증 | **완료** |
| [RF-010](RF-010-parameter-persistence.md) | 가상장치 파라미터 영구 저장 및 복원 | **완료** |
| [RF-011](RF-011-device-configuration.md) | 독립 장치 구성 및 다중 가상축 | **완료** |
| [RF-012](RF-012-docker-deployment.md) | Simulator Docker 패키징 및 실행 검증 | **보류** |
| [RF-013](RF-013-virtual-io.md) | Modular Device Profile 기반 Remote I/O·모델 연결 | **완료** |
| [RF-014](RF-014-dynamic-pdo-mapping.md) | 동적 PDO 매핑 지원 | **완료** |
| [RF-015](RF-015-axis-model-semantics.md) | 축 동작 모델의 운전 정책 및 호환성 검증 | **완료** |
| [RF-016](RF-016-cia402-profile-adapter.md) | CiA402 Drive 프로파일 및 F-KR CMMT 어댑터 | **완료** |
| [RF-017](RF-017-copley-fmu.md) | Copley FMU 초기 연동 | **완료** |
| [RF-018](RF-018-diagnostic-fault.md) | 공통 Diagnostic 및 모델 장애 격리 | **완료** |
| [RF-019](RF-019-parameter-management-api.md) | 가상장치 파라미터 관리 API | **보류** |
| [RF-020](RF-020-parameter-history.md) | 파라미터 revision 및 변경 이력 관리 | **보류** |
| [RF-021](RF-021-pneumatic-cylinder-fmu-improvements.md) | 공압 실린더 FMU 개선·정격 유량 설정 노출 | **보류** |
| [RF-022](RF-022-f-kr-cmmt-fmu.md) | F-KR CMMT 동작 모델 FMU 전환 | **완료** |
| [RF-023](RF-023-runtime-logging.md) | System / Device / Debug 로그 통합·출력 제어 | **완료** |
| [RF-024](RF-024-axis-velocity-resolution.md) | 직선 가상축 속도 지령·피드백 0.01 mm/s 분해능 지원 | **보류** |
| [RF-025](RF-025-remove-dedicated-nic-requirement.md) | Soft ESC구현에 전용 NIC필요 제약 조건 제거 | **보류** |
| [RF-026](RF-026-external-model-communication.md) | M3 · 외부 동작 모델 UDP 통신 | **완료** |
| [RF-027](RF-027-fmu-runtime-emulator.md) | M3 · FMU Runtime Emulator | **완료** |
| [RF-028](RF-028-device-profile-runtime.md) | M3 · Device Profile Runtime | **완료** |
| [RF-029](RF-029-cia402-drive-common-adapter.md) | M3 · CiA 402 Drive 공통 어댑터 | **완료** |
| [RF-030](RF-030-remote-io-common-adapter.md) | M3 · Modular Remote I/O 공통 어댑터 | **완료** |
| [RF-031](RF-031-simulation-time-manager.md) | M3 · Simulation Time Manager | **완료** |
| [RF-032](RF-032-external-model-fault-recovery.md) | M3 · 외부 모델 장애 처리 및 복구 | **완료** |
| [RF-033](RF-033-m3-ethercat-integration.md) | M3 · M3 EtherCAT 시스템 통합 검증 | **예정** |
| [RF-034](RF-034-omniverse-runtime-integration.md) | M3 · Omniverse 실환경 연동 검증 | **예정** |
| [RF-035](RF-035-dtc-omniverse-extension.md) | M3 · DTC 제공 Omniverse 범용 Extension | **예정** |

## 외부 연동 구상 — Soft ESC 범위 외 참고 이력

아래 문서는 과거 요구를 보존하며 외부 프로젝트의 진행 상태를 의미하지 않는다. Soft ESC 완료 기준에 포함하거나 후속 구현 목록으로 실행하지 않는다.

| RF | 내용 | 현재 분류 |
| --- | --- | --- |
| [RF-006](RF-006-command-feedback-router.md) | 명령·리드백 라우터 | **범위 외** |
| [RF-007](RF-007-mode-switching.md) | 외부 모드 전환 구상(참고 이력) | **범위 외** |
| [RF-008](RF-008-omniverse-sync.md) | Omniverse 축·IO 상태 동기화 | **범위 외** |
| [RF-009](RF-009-parameter-sync.md) | 실제·가상 장치 양방향 파라미터 동기화 | **범위 외** |

## 2026-11-26 제품 범위 요약

총 23개 요구 항목 중 **제품 범위 19개: 완료 15 / 진행 중 0 / 보류 4 / 예정 0**, 외부 구상 이력 4개다. Soft ESC는 CiA402 Drive와 EtherCAT Modular Device Profile 기반 Remote I/O를 동작 모델에 연결하는 독립 패키지다.

- RF-013: CPX-AP-I DI/DO/AI/AO·실제 FMU 연결·혼합 운전·Host 장애/복구·재구성/재검색 합의 범위 완료. 아날로그 수동/물리 FMU 왕복은 사용자 결정으로 생략. IO-Link·진단 PDO/이력/Emergency·외부 DT 연동은 제외.
- RF-015: 사용자 동의로 완료. 세부 경계 자동 시험·3축/혼합 물리 운전·저장 및 RF-022 FMU 회귀 근거를 인정하고 추가 물리 반복을 요구하지 않는다. Copley B8/Halt 등 기존 제한은 유지.
- RF-022: C++ 직선/회전 FMU·어댑터·Docker 및 1~5단계 검증 완료. 기존 혼합 구성, 직선/회전 4축, 저장/재시작·Host 장애/복구 통과. [물리 검증](../Validation/RF-022/stage5-20261126.md).
- RF-012: 보류. Demo 최종 3직선축·CPX/Loader 설정과 새 Linux PC/OS(Edge #2) 배포·재부팅 복원은 사용자 결정에 따라 추후 Demo 사양 장비 설정 시 함께 확인한다. 현재 벤치의 축+IO·저장/장애 복구 근거를 유지한다.
- RF-019/020: v1.0/DT Demo 범위 외 장기 구상. 구현 보류.
- RF-021: 정격 유량의 FMU 외부 설정은 DT Demo 완료 이후. v1.0은 현재 FMU를 사용한다.

DT/Sync·Pairing·정렬 절차·ROS2/Omniverse는 제품 실행 의존성이 아니다. IO-Link·회전 modulo/최단 경로 등 추가 확장·NIC 추가 시험은 기존 후속/보류 경계를 유지한다. 기존 완료 검증을 보존하고 변경 영향만 회귀한다. [제품 정의](../Design/ADR-001-system-architecture.md), [프로젝트 계획](../project-plan.md)를 따른다.

이하 날짜별 상태표와 잔여 항목은 당시 이력이다. 현재 판정은 위 요약과 개별 RF의 최신 범위를 우선한다.

## 2026-10-28 기존 검증 근거 대조

실제 축·IO + F-KR 2축 + Copley 2축 혼합 환경에서 이미 계속 운전·검증했다. 혼합 연결·물리 SDO/PDO·축 Fault Reset·모델 장애 격리·저장 복원을 신규 미검증 작업으로 반복 등록하지 않는다.

| RF | 판정 | 실제 남은 항목 |
| --- | --- | --- |
| RF-011 | 완료 | 현재 구성·다축 독립성 범위 없음. 기존 오프라인/사용자 물리 확인/RF-010·018 근거 반영 |
| RF-012 | 진행 중 | 배포 재현성, NIC 영향, Docker/native 지연, 동일 Edge 배치·외부 DT 경로 (Slave 자체 실패·복구는 11월 3일 확인) |
| RF-016 | 진행 중 | 현 구조 동일 조건 2축/4축 계측·이동 부하 회귀 |
| RF-017 | 완료 | 초기 연동 범위: 세부 이동·파라미터 효과·혼합 10분 계측 확인. 4ms 전수 준수는 보장하지 않음 |

성능 항목은 묶어서 검증할 수 있지만 기존 완료 기준을 임의 삭제하지 않았다. 30분 등의 신규 합격 조건은 정하지 않았다. 기존 저장/장애 격리 완료 근거는 RF-010/018을 따른다.

## 기록 위치

RF 본문에는 현재 범위·판정·실제 남은 항목을 둔다. 상세 과거 구현/시험 기록은 `Doc/Validation/RF-번호/`에 보관하고 본문에서 연결한다. 과거 JSON/native 명령과 당시 미완료 문구는 현행 계약이 아니다.

- [작업 일지](../Work_log.md) · [프로젝트 계획](../project-plan.md) · [TD 목록](../TD/README.md)
- RF-011 계측: [프레임·IPC](../Validation/RF-011/RF-011-timing-20260922.md), [Python](../Validation/RF-011/RF-011-python-timing-20260922.md), [OD 조회 최적화](../Validation/RF-011/RF-011-role-index-20261020.md).
- 현재 설정은 Simulator 자체 `.env`이며 영구 파라미터 JSON은 유지한다. Motion Server 설정 파일을 읽거나 공유하지 않는다.

## 2026-11-05 RF-014 완료

동적 PDO 매핑·영구 복원·장애 경계·PP 재개·축별 독립성 및 수정 이미지 적용 후 사용자 수동 회귀 확인을 반영했다. 합의 범위 잔여 항목 없음. 상세 근거는 [RF-014](RF-014-dynamic-pdo-mapping.md)를 따른다.

## 2026-11-05 성능 비교 반영

RF-016의 현재 구조 2축/4축·이동 부하 비교 완료. RF-012 Docker/native 비교도 완료하여 새 PC/OS 및 동일 Edge Master 배치만 남긴다. NIC 추가 검증·Omniverse는 기존 결정대로 보류/추후 범위다. [공통 보고서](../Validation/RF-016/runtime-comparison-20261105/README.md).
