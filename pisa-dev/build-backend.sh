#!/usr/bin/env bash
# Build only the backend modules ThingsBoard needs, without the Angular UI (the UI runs via `yarn start`).
set -e
cd "$(dirname "$0")/.."
export JAVA_HOME=$(/usr/libexec/java_home -v 17)
mvn install -Dmaven.test.skip=true -Dskip.ui.build=true -Dlicense.skip=true -pl application -am
