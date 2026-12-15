#!/usr/bin/env sh
# Render every PlantUML diagram to PNG and refresh the copies used by the report.
# Needs Java 11+ and plantuml.jar (https://plantuml.com/download); no Graphviz
# required (diagrams use the built-in Smetana layout).
#   PLANTUML_JAR=/path/to/plantuml.jar ./docs/uml/render.sh
set -e
cd "$(dirname "$0")"
JAR="${PLANTUML_JAR:-plantuml.jar}"
java -jar "$JAR" -charset UTF-8 -tpng -o ../out yeu-cau/*.puml nghiep-vu/*.puml kien-truc/*.puml \
  thiet-ke/*.puml trang-thai/*.puml csdl/*.puml
java -jar "$JAR" -charset UTF-8 -tpng -o ../../out thiet-ke/uc/*.puml
cp out/*.png ../bao-cao/hinh/
echo "rendered $(ls out | wc -l) diagrams"
