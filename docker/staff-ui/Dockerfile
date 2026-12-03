FROM openg2p/openg2p-registry-staff-ui:0.0.0-develop.716

RUN --mount=type=bind,source=patch-cascade-route.js,target=/mnt/patch-cascade-route.js \
    node /mnt/patch-cascade-route.js

RUN --mount=type=bind,source=patch-widget-ui.js,target=/mnt/patch-widget-ui.js \
    node /mnt/patch-widget-ui.js
