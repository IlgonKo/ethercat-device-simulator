# TD-007 파라미터 저장 메서드 검증 — 2026-12-07

- 상태: **완료 — 2026-12-08 사용자 수동 검증 확인 포함**
- 대상: [TD-007](../../TD/TD-007-parameter-save-method-lifecycle.md)
- 환경: Linux SSH 저장소, Docker 내부 compiler/FMPy 및 native F-KR/Copley FMU.
- [정량 결과·이미지 및 증거 해시](summary-20261207.json)

## 자동 시험

1. `tests.unit.test_parameter_save_method`: 지연 저장 중 Executing, 반복 Start 단일 실행, 초기화·Selection 변경 Abort 0x08000000, 불변 OD snapshot, 성공/실패 상태 유지, 기존 Control=0이어도 reset 쓰기 처리, 실패 후 재저장, 저장 완료까지 정상 종료 대기. 실제 adapter/native FMU와 임시 저장소를 사용했다. 파일 replace 실패 시 원본 보존도 확인했다.
2. `tests/integration/run_parameter_save_sdo.py`: F-KR와 Copley 각각 실제 CoE mailbox → Slave SDO gateway → Unix IPC → 모델/파일 저장 경로로 검증. 첫 저장을 의도적으로 지연, 두 번째는 ENOSPC, 세 번째는 재시도 성공. 각 단계에서 중복 Start 미실행, 상태·결과 유지, 정확한 Abort 바이트와 mailbox 정상 응답을 확인했다. 실패 주입은 시험 wrapper에만 존재한다.
3. 기존 파일 이관/저장·Jog·FKR·Copley·CPX·IO FMU·4축 동적 PDO/혼합 모델 회귀를 전체 Docker build에 포함했다. CTest 7 및 Python 204개 중 203 통과/Windows 전용 1 제외. 테스트 실패 없음.
4. `build/td007/docker-build.log`은 전체 원본 로그(ignored). 테스트의 의도된 오류 주입 로그와 테스트 실패를 구분한다.

재현: `bash scripts/docker/start.sh --build`의 Dockerfile build 테스트에 신규 시험도 포함된다. 현재 운영 세션을 변경하지 않고 재빌드하려면 `bash scripts/docker/build.sh` 또는 기존 Docker build 입력 준비 후 별도 태그로 build한다. 전체 자동 검증에는 NIC가 필요하지 않다.

## 운영 이미지 적용

- 사용자 준비 완료 후 실제/가상 6축 모두 속도 0·Operation Enabled 아님, 조작권 해제를 확인했다. 버스 자체는 여전히 OP였으므로 Simulator 교체 후 재연결이 필요했다.
- `.env`, 전체 state tar 및 기존 컨테이너 metadata를 `build/td007`에 보관했다. 이전 이미지는 `ethercat-device-simulator:pre-td007`, 새 이미지는 `:td007` 및 `:dev`.
- 공식 start.sh로 컨테이너 재생성·healthy 확인. 4 Slave, NIC enp1s0 준비. 기존 .env 해시 및 3축 영구 파라미터 파일 바이트는 유지했다. 데이터 스키마 이관 없음.
- F-KR FMU 재빌드 산출물은 이전과 동일한 해시다. 이번 변경은 저장 메서드/OD/파일 처리이며 FMU 운동 계산 변경은 없다.

## 실제 API 확인 경계

Motion Server 재연결이 `PARAMETER_REFRESH_FAILED` (실제 axis 0), `BUS_RECONNECT_FAILED`로 실패하여 `system/axis/param_save`에 진입하지 못했다. 최초 시험 클라이언트 heartbeat 0.2초 만료와 별도로, 시험 프로세스의 대기를 늘린 재시도에서도 서버가 `COMMUNICATION_FAILED`를 반환했다. Motion Server 파일은 수정하지 않았다. 사용자에게 서버 재시작·정상 연결을 요청했다.

준비된 시험은 가상 axis 3·4·5에 각각 연속 2회 저장, 가상 axis 3 직접 SDO로 Ended 유지와 Control=0 이후 Ready를 확인한다. 이동·Enable 명령은 포함하지 않는다. 원본 시험 기록은 Motion Server `.codex_output/softesc-td007-20261207`에 보관하며 최종 결과는 이 문서에 추가한다.


## 2026-12-08 사용자 수동 검증 완료

사용자가 남은 실제 저장 검증을 완료했다고 확인했다. 이를 근거로 TD-007을 완료 처리한다. 위 재연결 실패/대기 기록은 2026-12-07 당시 이력으로 보존한다. 실제 API 원본 로그와 축별 횟수·시간은 이번 확인에서 추가 수집하지 않았으며 자동 시험 결과로 표현하지 않는다.
