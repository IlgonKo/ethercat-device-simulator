# RF-023 로그 통합 검증 — 2026-11-30

- 문서 구분: **검증 기록**
- 대상: [RF-023](../../RF/RF-023-runtime-logging.md)
- 결과: 합의 범위 통과. [기계 판독 요약](summary-20261130.json)

## 자동 시험

- Docker CTest 7개 통과.
- Python unit 137개 실행: 성공, Windows PySOEM 전용 시험 1개 환경 사유 skip.
- 새 로그 시험 9개: Python/C++ 8개 카테고리 조합, UTC/run ID/JSON/text, 주기·비활성 경로,
  legacy 우선순위, 잘못된 옵션, 출력 대상 오류, 로그 OFF Fault 상태·Reset 제한·저장 복원,
  축/IO 스냅샷 무계산, IO Debug 계측의 모델 식별자와 동일 step 횟수.
- F-KR FMU 12개, IO FMU 12개, Copley FMU 8개 통과.
- 기존 4축 mapping·PP 이동·저장/복원·저장 실패 복구, CPX 2-station 통신/모델 오류 경계,
  IPC 지연/종료/stale session/request/비활성 barrier 회귀 통과.
- `tests/integration/validate_logging_gateway.py`: NIC 없이 실제 Mailbox 응답 생성 경로 시험.
  Device OFF: 로그 0개. ON: SDO 로그 50개. 두 경우 모두 wire Abort 형식·읽기전용/미존재 OD·잘못된 subindex/길이·mode 거부,
  거부 후 정상 SDO 및 PDO operation-enabled 검증 통과.
- 빌드 초기의 회귀 실패는 기존 시험이 오류 문자열을 stderr에서만 찾던 부분이다.
  통합 stdout 로그도 검사하도록 수정했으며 최종 전체 빌드는 통과했다. 판정 조건/Abort/저장 불변 조건은 유지했다.

## 실제 Docker / EtherCAT 확인

- Soft ESC: Edge-ubuntu. Motion Server: DT-Demo. 실제 장비 없는 3축+CPX/Loader 운영 설정.
- 재기동 전 축 3개 속도 0 및 조작권 미점유 확인. Motion Server를 정지하고 새 Simulator 이미지 적용 후 재기동.
- System/Device/Debug 모두 ON, JSON: 814개 행 전체 파싱 성공, ERROR 0.
  System lifecycle/configuration/storage/EtherCAT와 Device 축/IO/SDO, Debug contract/timing 확인.
- 실제 SDO 초기화 324 request + 324 response. Abort는 위 별도 자동 시험에서 검증.
- 축 주기 로그: 축별 16개 표본, 약 1.004~1.011초. IO 22개 표본, 약 1.000~1.009초.
  Loader 모델별 IO 계산 통계도 확인. 설정 1초 주기이며 hard real-time 보장은 아니다.
- 전체 OFF: 기동 health 정상, runtime stdout/stderr 로그 0 byte.
- 최종 System ON / Device OFF / Debug OFF / text로 복원 후 재기동.
  4 Slave OP, Motion Server initialized=true/runtime_state=normal, WKC=12/12, 축 3개 속도=0.
- Enable/이동/DO 명령을 별도로 전송하지 않았다. 서버의 기존 초기화 절차는 수행했다.
- 세 카테고리 선택은 출력에만 적용하며 저장 파라미터나 PDO/Fault 계약을 변경하지 않았다.

## 운영 설정과 범위

- 기존 컨테이너는 `build/compose.dt-loader-test.env`의 Loader 연결을 사용 중이었다.
  이 실제 운영 연결을 `.env`에 보존하여 일반 `scripts/docker/start.sh`로 재기동하도록 통일했다.
- `.env`와 `.env.example`에 3개 스위치 및 2개 주기/format을 반영했다.
- 새 실행 이미지는 :dev만 갱신한다. 기존 v1.0.0 Git 태그·:1.0.0 이미지·공개 FMU는 변경하지 않는다.
- Debug 통계/SDO 다량 출력은 계측·출력 비용이 있다. 이번 시험은 기능 회귀와 로그 계약 검증이며 RT 성능 인증이 아니다.
- 기존 loader0 `IO scheduler and FMU time differ` 장기 운전 오류의 계산 로직은 변경하지 않았다.
