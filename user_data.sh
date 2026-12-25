#!/bin/bash
dnf update -y
dnf install -y nginx
echo "<h1>AutoHeal Target: HEALTHY</h1>" > /usr/share/nginx/html/index.html
systemctl start nginx
systemctl enable nginx
