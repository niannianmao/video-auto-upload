# 可以访问4040端口查看ngrok的公网地址

nohup env -u http_proxy -u https_proxy -u HTTP_PROXY -u HTTPS_PROXY -u all_proxy -u ALL_PROXY ngrok http --domain=your-ngrok-domain 6000 > ngrok.log 2>&1 &


