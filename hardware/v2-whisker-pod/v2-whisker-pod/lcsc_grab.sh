#!/bin/zsh

COMPONENT_NUMBER=$1

easyeda2kicad --full --lcsc ${COMPONENT_NUMBER} --output "$PWD/whisker-pod-library/whisker-pod.kicad_sym" --overwrite
