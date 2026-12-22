# Both images are locked by digest after input preparation.
ARG BASE_IMAGE=python@sha256:d764629ce0ddd8c71fd371e9901efb324a95789d2315a47db7e4d27e78f1b0e9
ARG BUILDER_IMAGE=python@sha256:17b9724493d916f56565c131f389faff2597f46dec6ce09516f95125bc9f519f
FROM ${BUILDER_IMAGE} AS builder
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /workspace
COPY docker/wheels /tmp/wheels
COPY docker/requirements-fmi.txt /tmp/wheels/
RUN grep '^cmake==' /tmp/wheels/requirements-fmi.txt > /tmp/native.txt \
 && python3 -m pip install --no-index --find-links=/tmp/wheels --require-hashes -r /tmp/native.txt
COPY docker/dependency-inputs.json docker/build-native.py /workspace/docker/
COPY docker/inputs /workspace/docker/inputs
RUN python3 docker/build-native.py
COPY CMakeLists.txt /workspace/
COPY third_party/KickCAT /workspace/third_party/KickCAT
COPY src/ethercat_slave /workspace/src/ethercat_slave
COPY tests/integration /workspace/tests/integration
RUN cmake -S . -B build/native -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=/opt/deps \
 && cmake --build build/native --target cmmt_simulator test_ipc_schedule --parallel 2 \
 && ctest --test-dir build/native -R '^ipc_schedule$' --output-on-failure

FROM ${BASE_IMAGE} AS base
WORKDIR /opt/dtc
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/dtc/src:/opt/dtc
COPY --from=builder /workspace/build/native/cmmt_simulator /opt/dtc/bin/
COPY device_descriptions /opt/dtc/device_descriptions
COPY src/functional_model /opt/dtc/src/functional_model
COPY src/device_profile_runtime /opt/dtc/src/device_profile_runtime
COPY docker/dtc_service.py /opt/dtc/docker/
ENTRYPOINT ["python3", "/opt/dtc/docker/dtc_service.py"]

FROM base AS check
COPY tests /opt/dtc/tests
COPY src/fmu_runtime_emulator/communication /opt/dtc/src/fmu_runtime_emulator/communication
COPY dtc/.env.example dtc/remote-io.env.example /opt/dtc/dtc/
RUN DTC_TEST_BINARY=/opt/dtc/bin/cmmt_simulator DEVICE_SIMULATOR_SYSTEM_LOGS=0 \
    python3 -S -m unittest discover -s tests/dtc -t . -p 'test_dtc_*.py' -v \
 && python3 -S docker/dtc_service.py --env-file dtc/.env.example --validate \
 && python3 -S docker/dtc_service.py --env-file dtc/remote-io.env.example --validate \
 && touch /tmp/verified

FROM base AS runtime
COPY --from=check /tmp/verified /opt/dtc/verified
RUN ! command -v g++ && python3 -c "import importlib.util as i; assert all(i.find_spec(m) is None for m in ('fmpy','fmu_runtime_emulator','functional_model.runtime.fmi'))" \
 && test -z "$(find /opt/dtc -iname '*.fmu' -print -quit)"
