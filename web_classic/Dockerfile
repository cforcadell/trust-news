# Frontend Assermetry - HTML + JS + Nginx
FROM nginx:1.25-alpine

COPY ./app/index.html /usr/share/nginx/html/index.html
COPY ./app/js/i18n.js ./app/js/app.js /usr/share/nginx/html/js/
COPY ./app/css/style.css ./app/css/ux2.css /usr/share/nginx/html/css/
COPY ./app/fonts/inter-latin-400-normal.woff2 ./app/fonts/inter-latin-500-normal.woff2 ./app/fonts/inter-latin-600-normal.woff2 ./app/fonts/inter-latin-700-normal.woff2 /usr/share/nginx/html/fonts/
COPY ./app/img/assermetry_favicon.svg /usr/share/nginx/html/img/
