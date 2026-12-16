#!/usr/bin/env bash
# Run ThingsBoard server from source. Needs: PostgreSQL on localhost:5432 and ./build-backend.sh done once.
set -e
if [ ! -d "$HOME/.m2/repository/org/thingsboard/ui-ngx/4.3.1.9" ]; then
  echo "Backend chua build xong. Chay ./build-backend.sh truoc (phai thay BUILD SUCCESS)."; exit 1
fi
cd "$(dirname "$0")/../application"
export JAVA_HOME=$(/usr/libexec/java_home -v 17)
export EDGES_RPC_PORT=17070          # port 7070 is busy on this Mac
export DEFAULT_INACTIVITY_TIMEOUT=7200    # seconds; SAWACO loggers report every 10-15 min with up to 60 min delay
mvn spring-boot:run -Dspring-boot.run.jvmArguments="-Xms512m -Xmx1536m"
