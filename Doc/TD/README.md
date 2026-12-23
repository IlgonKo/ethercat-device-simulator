# TD 항목 목록

미해결 기술 문제와 보류한 후속 작업을 관리한다. 등록은 해결 완료를 의미하지 않는다.

## v1.0 / DT Demo 유지보수

DT Demo 완료 전에는 버그 및 이미 구현된 기능의 미비점만 TD로 보완한다. 신규 기능 RF 구현은 진행하지 않으며 기능 확대를 TD로 우회하지 않는다. 각 TD는 재현/기존 계약/수정 영향/검증 근거를 기록한다. 필요한 수정은 1.0.x 패치 릴리즈로 제공할 수 있다. [ADR-011](../Design/ADR-011-v1-maintenance-policy.md), [v1.0 릴리즈](../Releases/v1.0.0.md)를 따른다.

| 항목 | 문제 | 상태 | 관련 RF |
| --- | --- | --- | --- |
| [TD-001](TD-001-sdo-abort-response.md) | KickCAT SDO Abort 명령 0x83로 인한 PySOEM PacketError | 보류 / 응답 래퍼 구현, 전체 완료 근거 대조 필요 | RF-002-1, RF-003 |
| [TD-002](TD-002-io-fmu-time-drift.md) | IO 스케줄러/FMI 실행기 시간 계산 차이로 약 9시간 50분 후 모델 정지, 마지막 IO 값 유지 | 완료 / 수정·검증·운영 적용 완료 | RF-013; 회귀 영향 RF-017/022 |
| [TD-003](TD-003-f-kr-fault-reset-latch.md) | F-KR 코어가 Controlword 0으로 Fault 해제 | 완료 / 수정·자동 검증·사용자 운영 연동 확인 | RF-015/018/022 |
| [TD-004](TD-004-stop-with-invalid-environment.md) | 잘못된 .env가 Docker 종료를 차단 | 완료 / 종료 경로 수정·검증 | RF-012 |
| [TD-005](TD-005-user-facing-error-output.md) | 오류 시 내부 코드·Traceback 노출 및 설정 오류 안내 부족 | 등록 / 미착수 | RF-012/023 |
| [TD-006](TD-006-jog-speed-od.md) | F-KR Jog Low·High OD 공개·속도 반영·저장 누락 | 구현·자동 검증·운영 기동 완료 / Master 확인 대기 | RF-015/022 |
| [TD-007](TD-007-parameter-save-method-lifecycle.md) | 0x2005 저장 완료 상태·초기화·중복 실행 처리 누락 | 완료 (2026-12-08 사용자 수동 검증 포함) | RF-010 |
| [TD-008](TD-008-velocity-pdo-float32-roundoff.md) | F-KR 0x606C 속도 피드백의 정수 경계 오차로 보고된 속도 크기가 1카운트 작음 | 완료 · 2026-12-10 Sync X축 Jog Low/High 양방향 계측 | RF-015/022 |
| [TD-011](TD-011-io-model-step-watchdog.md) | I/O 동작 모델별 Watchdog 추가 — 개별 Step 정지와 공통 Host 시간 초과 구분 | 등록 / 구현 미착수 · 12월 23일 로그 분석 | RF-013/018 |

## M3 동작 모델

| 항목 | 문제 | 상태 | 관련 RF |
| --- | --- | --- | --- |
| [TD-009](TD-009-f-kr-fault-reset-rising-edge.md) | F-KR CMMT FMU가 B7 유지 중 재발한 Fault까지 해제 | [완료 / v2 코어·FMU 검증](../Validation/RF-029/2026-12-21-td-009-fault-reset.md) | RF-015/018/022 · [RF-029](../RF/RF-029-cia402-drive-common-adapter.md) |
| [TD-010](TD-010-f-kr-homing-statusword.md) | F-KR 직선·회전 FMU의 Homing B13·B12·B10 상태 조합 수정 | [완료 / v2 코어·FMU 검증](../Validation/RF-029/2026-12-21-td-010-homing.md) | [RF-029](../RF/RF-029-cia402-drive-common-adapter.md) · Motion Server TD-061 |

[작업 일지](../Work_log.md) · [RF 목록](../RF/README.md)
