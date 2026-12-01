# RF-023 — 실행 로그 분류·가독성·출력 제어

- 현재 상태: **완료**
- 등록일: 2026-11-30
- 상태 상세: 2026-11-30 구현·Docker 전체 회귀·SDO wire ON/OFF·실제 3축+CPX/Loader 로그 및 OP/WKC 검증 완료. 기본 설정으로 운영 복원.
- 근거: 사용자가 RF 등록·구현을 명시적으로 요청한 v1.0 유지보수 방침의 개별 예외. 다른 보류 RF는 재개하지 않는다.

## 확정 계약

| 카테고리 | 내용 | 기본값 |
| --- | --- | --- |
| System | Lifecycle / Configuration / EtherCAT / Diagnostic / Storage | ON |
| Device | Axis status / IO status / SDO 요청·결과·Abort | OFF |
| Debug | Cycle stats / 전체 OD·PDO 정의 / 내부 상세 / traceback | OFF |

- DEVICE_SIMULATOR_SYSTEM_LOGS=1, DEVICE_SIMULATOR_DEVICE_LOGS=0, DEVICE_SIMULATOR_DEBUG_LOGS=0.
- DEVICE_SIMULATOR_DEVICE_LOG_PERIOD=1.0: 축·IO 상태 요약 주기(초). SDO는 요청·응답 발생 시.
- DEVICE_SIMULATOR_DEBUG_LOG_PERIOD=1.0: 성능 통계 주기(초). 정의 출력은 초기화 시, traceback은 예외 시.
- 세 카테고리는 독립적이며 Debug ON이 Device/System ON을 의미하지 않는다.
- 출력에 ISO 8601 UTC 시각, 중요도, 카테고리, 세부 종류, 발생 프로세스, run_id, 장치 대상을 포함한다.
- 기본 text, DEVICE_SIMULATOR_LOG_FORMAT=json 선택 가능. Docker의 단일 로그와 기존 rotation 유지.
- .env 변경은 컨테이너 재생성 후 적용. 동적 설정 API는 범위 밖이다.
- OFF는 출력만 억제한다. Fault 검출·진단 데이터·상태 반영·SDO Abort·복구·영구 저장 의미는 유지한다.
- 활성 주기는 유한한 양수만 허용. 비활성 카테고리의 주기는 사용하지 않는다.
- 전체 정의 기본 출력 제거. 기존 contract.json 생성은 유지하며 Debug에서만 정의를 출력한다.
- 기존 CYCLE_STATS_LOGS는 신규 DEBUG_LOGS가 없을 때만 호환 입력으로 수용하고 신규 설정을 우선한다. 내부 --timing 시험 진입점은 유지한다.
- 주기 상태는 로컬 캐시/OD 스냅샷에서 읽는다. 추가 SDO·FMI 호출이나 모델 step을 발생시키지 않는다.
- 반복 Fault는 기존 발생/해제 정책을 유지한다. 로그 출력 실패를 모델 Fault로 승격하지 않는다.

## 구현·검증 계획

1. Python/C++ 출력 규칙·설정 검증 및 문서 정리.
2. 실행·설정·저장·진단·EtherCAT 전환·SDO 경로 통합, 주기 축/IO 스냅샷 추가.
3. 카테고리 독립성, 주기, JSON/text, Fault/SDO/저장 불변성 자동 시험.
4. Docker 전체 빌드 회귀, 운영 구성 새 이미지 적용·로그 및 health 확인.

기존 loader0 계산 오류는 별도 동작 문제이며 이 RF에서 모델 계산식을 변경하지 않는다.

## 완료 근거

[검증 기록](../Validation/RF-023/validation-20261130.md) 및 [요약](../Validation/RF-023/summary-20261130.json).
Python/C++ 카테고리 독립성, 1초 주기, 로그 OFF 상태/저장 불변성, SDO Abort wire 회귀,
Docker all-on JSON/all-off 무출력, 기본 System-only 운영 및 WKC 12/12 확인. 합의 범위 잔여 없음.
