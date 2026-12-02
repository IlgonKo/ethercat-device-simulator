# TD-006 Jog 속도 OD 구현 검증 — 2026-12-02

- 상태: **구현·자동 검증·운영 이미지 기동 완료 / Motion Server 수동 확인 대기**
- 대상: [TD-006](../../TD/TD-006-jog-speed-od.md)
- 기준: Linux main 1c503861bf2025dc466e3c9dfb9d896c9a592f2f 이후 작업 트리.

## 구현 결과

- F-KR에서 0x2186:02/05를 REAL32 SDO 읽기·쓰기로 공개했다. 직선은 m/s(0.010/0.020), 회전은 deg/s(10/20), FMU 회전 입력은 rad/s다. 기본 PDO와 Copley 모드는 유지했다.
- 새 FMI Float64 입력 jog_low_velocity/jog_high_velocity를 직선·회전 FMU에 추가했다. 단일 OD → 어댑터 변환 → 동작 모델 입력 경계를 유지한다.
- Jog 시작 때 Low·High 쌍을 고정한다. SDO 쓰기는 OD 재조회/저장에 즉시 반영되지만 현재 Jog에는 영향을 주지 않는다. 현재 운전 중 Low↔High 전환도 시작 시 값 쌍을 사용하고, 정지 후 새 Jog에서 변경값을 사용한다.
- 명시적 Low/High는 PP Profile Velocity에서 분리했으며 기존 속도 제한·가감속·Stop/Disable/Quick Stop 및 Fault 상태 전이는 유지했다.
- 기존 선택 비트 미지정 경로의 half-cap 근사 및 두 비트 동시 설정 시 High 우선은 유지한다. 이번 시험은 제조사 전체 two-phase Jog 동작 지원을 의미하지 않는다.
- CMMT ESI에는 Rx 매핑 가능으로 정의돼 있지만 현재 두 속도 항목은 SDO 전용이다. 지원하지 않는 PDO 업데이트를 광고하지 않는다.
- 저장 스키마 4. 구형 파일 자동 이관은 없으며 기존 명시적 오프라인 도구에 schema 3 처리를 추가했다. 원본 백업·기존 값 유지·엄격한 데이터 검증을 확인했다.

## 검증 결과

| 시험 | 결과 |
| --- | --- |
| CTest | 7개 통과 |
| 단위 시험 | 154개 중 153 통과, Windows PySOEM 전용 1 제외 |
| 기존 실제 F-KR FMU 회귀 | 12개 통과 |
| 신규 Jog 속도 시험 | 10개 통과, 직선·회전 하위 사례 포함 |
| 실제 CoE 메일박스 → Slave gateway → Unix IPC → 모델 | 직선·회전 모두 통과 |
| 실제 IO FMU 회귀 | 13개 통과 |
| 실제 Copley FMU 회귀 | 8개 통과 |
| 4축 동적 매핑·혼합 모델·모션·저장 실패 복구·IPC 재매핑 | 기존 Docker 통합 시험 통과 |
| 별도 컨테이너 저장 후 새 컨테이너에서 복원 | 직선·회전 Low/High 모두 통과 |

Jog 시험은 기본값·SDO 재조회·Profile Velocity 독립성·Low/High 선택·양방향·변경 보류·감속 중 변경·Halt/Disable/Quick Stop 이후 새 시작·0 속도·축별 독립성·속도 제한·저장/미저장 차이·구형 스키마 거부/명시적 이관·손상 저장 파일 검증 및 남아 있는 Python 모델을 포함한다.

CoE 시험은 4바이트 expedited upload/download, 실제 little-endian REAL 값, 음수·NaN Abort 0x06090030, 길이 오류 Abort 0x06070010, 거부 후 기존 값 유지 및 후속 Statusword 응답을 확인했다. 시험에서 실제 ESC mailbox-ready 표시와 응답 크기/에코 주소도 검증한다. NIC 없이 구성한 통합 시험이며 물리 Master 시험으로 표현하지 않는다.

처음 빌드는 신규 Python 보존 모델 시험이 존재하지 않는 step()을 호출하여 실패했다. 시험을 기존 model_update() 진입점으로 수정한 뒤 최종 전체 빌드는 통과했다. frozen tests/reference는 수정하지 않았고 기존 비교 시험에서는 동일 High 속도를 명시적으로 입력한다. 새 속도 의미는 신규 시험으로 따로 검증했다.

## 산출물 및 운영 범위

- 새 이미지: ethercat-device-simulator:td006.
- [기계 판독 결과·이미지/FMU/소스 해시](summary-20261202.json).
- [컨테이너 간 저장·복원 결과](container-storage-20261202.json).
- 두 FMU와 provenance는 Linux model_artifacts에 갱신했다. 이전 파일은 build/td006/before-fmus에 보관했다. 이미지·FMU ZIP 내 소스·작업 트리 소스·provenance SHA-256 일치를 확인했다.
- 최종 빌드 로그는 build/td006/docker-build.log, 첫 실패 로그는 build/td006/docker-build-first.log에 보관했다.
- 운영 컨테이너 207e4dd1da61은 기존 21ece2e36d4a 이미지와 healthy 상태를 유지했다. 기존 :dev 태그·.env·운영 state·Motion Server는 변경하지 않았다. TD-006의 물리 연동/운영 적용은 아직 수행하지 않았다.

## 후속 운영 적용

현재 운영은 schema 3 저장 파일과 이전 이미지 조합이다. 새 이미지 적용 시에는 Motion Server 연결과 Simulator를 정지한 뒤 저장 파일을 백업하고, 새 이미지의 명시적 오프라인 storage.migrate 명령으로 F-KR 축마다 mode와 axis-id를 지정해 이관해야 한다. 새 도구는 기본 Low/High만 추가하고 기존 속도/위치 제한 등은 보존한다. Copley 저장 스키마는 1을 유지한다.

예시(저장소 루트, 운영 정지 및 백업 후, 실제 축 이름/모드를 확인):

~~~bash
docker run --rm --network none --read-only --tmpfs /tmp:exec,mode=1777 \
  -v "$PWD/state:/state" --entrypoint python3 ethercat-device-simulator:td006 \
  -m functional_model.storage.migrate --store /state \
  --axis-id virtual-axis-0 --mode linear
~~~

이관 후 새 이미지를 운영 태그로 적용하고 공식 시작 스크립트로 기동한다. Motion Server에서 Low/High 조회·설정·다음 Jog 적용을 확인하면 TD-006 운영 검증을 마무리한다. 위 절차는 이번 작업에서 운영 저장소에 실행하지 않았다.

## 운영 적용 결과 — 2026-12-02 후속 요청

사용자가 기존 컨테이너를 정지·제거한 뒤 새 이미지 실행을 요청했다. 위의 운영 미적용 기록은 자동 시험 완료 시점이며 아래 결과로 갱신한다.

- 전체 state 백업: build/td006/deployment-20261202/state-before.tar. 이전 이미지 보존 태그: ethercat-device-simulator:before-td006.
- 3개 직선축 virtual-axis-0/1/2를 복사본에서 먼저 검증한 뒤 운영 파일을 명시적으로 schema 3 → 4로 이관했다. 기존 identity와 모든 파라미터 값을 바이트 단위로 보존하고 2186:02/05 두 항목만 추가했다. Low 10 mm/s, High 20 mm/s이며 축별 .schema3.bak도 남겼다. PDO 매핑 해시는 동일하다.
- 최초 이관 사전 검증에서 호스트 FMU 경로가 컨테이너 안에 없어 실패했다. 운영 파일 변경 전이었고 이관용 모델 인스턴스의 artifact 경로를 이미지 기본 경로로 정규화하여 다시 검증했다.
- 검증 이미지를 :dev에 적용하고 공식 start.sh로 기동했다. running/healthy, 축 3개·CPX 1개 준비, 파라미터·PDO 매핑 복원, enp1s0 열기 및 오류 로그 없음 확인.
- 실행 FMU 해시는 검증 산출물과 일치한다. .env 해시도 그대로이며 3축 실행 contract에 두 Jog OD 공개를 확인했다. 기동 시 EtherCAT OP는 아직 확인되지 않았으며 Motion Server 재연결·초기화 및 새 Jog 수동 확인은 남아 있다.
- [배포 검증](deployment-20261202.json), [운영 데이터 이관 결과](migration-20261202.json).
