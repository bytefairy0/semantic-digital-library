#!/usr/bin/env bash
# Start GraphDB Desktop with a descriptive HTTP User-Agent.
# Wikidata rejects federated SERVICE calls that use Java's default user agent
# ("Please set a user-agent and respect our robot policy"), so CQ10-CQ12 fail without this.
# Windows: set the same variable once, then restart GraphDB Desktop:
#   setx JAVA_TOOL_OPTIONS "-Dhttp.agent=SemanticDigitalLibrary-StudentProject/1.0_(AI311_KRR_course_project;_GraphDB_federation)"
export JAVA_TOOL_OPTIONS='-Dhttp.agent=SemanticDigitalLibrary-StudentProject/1.0_(AI311_KRR_course_project;_GraphDB_federation)'
cd "$HOME"  # so JVM crash logs never land in the repo
setsid nohup /opt/graphdb-desktop/bin/graphdb-desktop >/dev/null 2>&1 &
echo "GraphDB starting... open http://localhost:7200 in ~15 s"
