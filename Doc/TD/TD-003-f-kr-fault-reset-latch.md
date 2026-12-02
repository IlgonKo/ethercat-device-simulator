# TD-003 — F-KR 코어의 Controlword 0에 의한 Fault 해제

- 상태: **완료 / 수정·자동 검증·운영 연동 확인 완료**
- 등록일: 2026-12-01
- 책임: Soft ESC F-KR 동작 모델
- 관련: [RF-015](../RF/RF-015-axis-model-semantics.md), [RF-018](../RF/RF-018-diagnostic-fault.md), [RF-022](../RF/RF-022-f-kr-cmmt-fmu.md), [ADR-008](../Design/ADR-008-diagnostic-fault.md)

## 재현 및 영향

F-KR C++ 코어에 Fault를 주입한 뒤 Controlword 0을 보내면 Fault(0x0008)가 Switch On Disabled(0x0040)로 해제됐다. 직선·회전 두 variant 모두 재현됐으며, 남아 있는 Python 상태 머신에도 동일 조건이 있었다. Fault 상태를 확인하기 전에 Disable Voltage 조건을 공통 처리한 것이 원인이다.

Soft ESC 실행부의 AxisFault가 이미 검출한 Fault는 별도 래치한다. 어댑터 Fault·드라이브 Fault 보고·실행 오류에서 Controlword 0을 반복해도 외부 Statusword의 Fault는 유지되는 것을 확인했다. 따라서 코어 결함과 외부 런타임 보호를 구분한다. 실행부 보호에 의존해 동작 모델 결함을 남기지 않는다.

Copley 실제 FMU는 Fault 원인을 해제한 뒤에도 Controlword 0으로 Fault를 해제하지 않았으며 명시적 Reset 후 해제됐다. Copley 모델 변경은 필요하지 않다.

## 수정 계약

- Fault에서는 Controlword bit7(Fault Reset)이 없는 모든 명령에 대해 Fault를 유지한다. Controlword 0, Shutdown, Switch On, Enable, Halt도 해제 수단이 아니다.
- 명시적 Fault Reset은 기존대로 Switch On Disabled로 전이한다. 초기 준비 0x0006 → 0x0007 및 마지막 명시적 0x000F/Enable은 그대로 유지한다.
- 코어의 기존 bit7 명령 해석을 유지한다. Soft ESC 실행부의 Reset 상승 에지·원인 해소 확인·reset-low 검증·새 Enable 조건을 변경하지 않는다.
- Fault 진입 시 운동 취소, 위치·완료된 원점 참조 보존, 미완료 Homing 취소, 정상 상태 및 Quick Stop 전이는 유지한다.
- FMI 실행 실패·Host 장애는 기존 수동 재시작 정책을 유지한다. 이를 드라이브 Fault Reset으로 해제하지 않는다.
- native 코어와 남아 있는 Python 상태 머신을 함께 수정한다. 동결된 tests/reference는 과거 기준으로 보존하고 Fault 수정 차이를 명시한다.
- 공개 FMU 입력·Fault 주입 변수·관리 API·PDO/SDO 계약은 추가하지 않는다. Motion Server 준비 절차 수정은 별도 프로젝트 책임이다.

## 검증 계획

- 수정 전 새 native 회귀 시험 실패 재현, 수정 후 직선·회전 코어의 UInt16 Controlword 전체 검사.
- Python 상태 머신의 Fault 검사 및 비-Fault 상태 전이 전체를 동결 기준과 비교.
- Fault 유지·명시적 Reset 후 기존 준비 순서·위치/원점 보존·Homing 취소.
- Soft ESC 실행부의 Fault 래치, 비활성화·SDO/PDO 보고, Reset 복구 및 실행 실패의 재시작 요구 유지.
- 두 FMU 재빌드·FMI 검증·소스/산출물 SHA-256 기록, 실제 F-KR 및 Copley/IO 회귀.
- 운영 컨테이너 교체와 물리 시험·커밋/푸시는 이번 수정 요청과 구분해 실제 수행 시 기록한다.

## 결과 — 2026-12-01

수정 전 회귀 실패 및 수정 후 코어/Python 전체 명령 검사가 통과했다. 직선·회전 FMU 재빌드·FMI 검증과 단위 148개(147 통과/Windows 전용 1 제외), CTest 7개, 실제 FMU F-KR 12·IO 13·Copley 8개 및 Docker 통합 회귀가 완료됐다. [검증 기록](../Validation/TD-003/validation-20261201.md).

사용자의 추가 요청으로 새 dev 이미지를 기동했다. 컨테이너 health, 4개 Slave 준비, 저장값 복원과 실행 FMU 해시를 확인했다. Motion Server도 별도 이미지 빌드·재기동 중이므로 사용자가 Master 연동 시험은 추후 별도로 진행하기로 결정했다. OP/WKC·Servo On·물리 Fault Reset 시험은 이번 완료 범위에 포함하지 않는다. 기존 상태 전이/공개 인터페이스는 유지한다. 수정 및 검증 근거는 이 문서를 포함하는 Git 변경 이력으로 추적한다.

## 최종 평가 — 2026-12-02

사용자가 Motion Server와 연동하여 하루 이상 운전 중임을 확인했다. Fault Reset 세부 동작도 현재 구현에 문제가 없는 것으로 최종 결론이 났으며, 12월 1일 상태가 전이되지 않은 원인은 드라이브 설정이었다고 확인했다. 이는 사용자 수동 검증 결과이며 기존 자동 시험과 구분한다.

기존 코어 전체 명령·Reset/상태 전이·FMU 회귀 근거, 새 이미지 적용 확인, 사용자 연동/운전 및 Fault Reset 정상 확인을 종합하여 TD-003을 완료 처리한다. 12월 1일 기록의 연동 시험 별도 진행은 당시 상태이며 현재 보류 항목으로 남기지 않는다. Motion Server 소스는 이 작업에서 수정하지 않는다.
