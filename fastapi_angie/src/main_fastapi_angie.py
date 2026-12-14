# -*- coding: utf-8 -*-

import os, uvicorn, traceback, hashlib, logging, redis, bd_script
import starlette.status     as status
from   config               import db_config
from   bd_script            import ASYNC_SELECT, ASYNC_INSERT
from   fastapi              import FastAPI, Request, Response
from   fastapi.responses    import RedirectResponse
from   redis.lock           import Lock
from   anyio.lowlevel       import RunVar
from   anyio                import CapacityLimiter
def hash_g(data): return hashlib.sha256(str(data).encode('utf-8')).hexdigest()

bd_script.db_config_local = db_config
redis_access = redis.StrictRedis(host=os.getenv("REDIS_HOST", "localhost"), port=6379, decode_responses=True)
global_lock = Lock(redis_access, "global_lock")

app = FastAPI()

def safe_page(path):
    base = os.path.realpath(os.path.dirname(path))
    full = os.path.realpath(path)
    return full if full.startswith(base + os.sep) else None

logger = logging.getLogger()
logger.setLevel(logging.INFO)
ch = logging.StreamHandler()
fh = logging.FileHandler(filename='/app/logs/main.log', mode="a")
formatter = logging.Formatter(
    "%(asctime)s - %(module)s - %(funcName)s - line:%(lineno)d - %(levelname)s - %(message)s"
)

ch.setFormatter(formatter)
fh.setFormatter(formatter)
logger.addHandler(ch)
logger.addHandler(fh)

try:
    @app.on_event("startup")
    async def startup_event():
        logger = logging.getLogger("uvicorn.access")
        handler = logging.FileHandler(filename='/app/logs/api.log', mode="a")
        handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        logger.addHandler(handler)
        RunVar("_default_thread_limiter").set(CapacityLimiter(1000))
        SESSID = [[hash_g(f"{user['email']}_|||_{user['password']}"), str(user['status'])] for user in (await ASYNC_SELECT("users", ["email", "password", "status"]))]
        for SESS in SESSID:
            with global_lock:
                redis_access.set(SESS[0], SESS[1])

#LOGIN-----------------------------------------------------------------------------------------------------------------------------------------------

    @app.post("/login")
    async def login(request: Request):
        try:
            headers = dict(request.headers)
            host = headers.pop("host")
            cookies = request.cookies
            data = await request.form()
            if 'email' in data and 'password' in data:
                data_user = await ASYNC_SELECT("users", ["status", "email", "password"], w_s=True, w_c="email", w_d=data['email'], add=f" AND password = '{data['password']}'")
                if len(data_user) != 0:
                    r = RedirectResponse(f"/{'panel/user/index.html' if data_user[0]['status'] == 0 else 'panel/admin/index.html'}", headers={}, status_code=status.HTTP_302_FOUND)
                    r.set_cookie("SESSID", hash_g(f"{data_user[0]['email']}_|||_{data_user[0]['password']}"))
                    return r
                else:
                    return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)
            else:
                return Response(status_code=403)

        except Exception:
            logger.error(f"{traceback.format_exc()}\nlogin")
            print(traceback.format_exc())
            return Response(status_code=404)

#REGISTER--------------------------------------------------------------------------------------------------------------------------------------------

    @app.post("/register")
    async def register(request: Request):
        try:
            headers = dict(request.headers)
            host = headers.pop("host")
            cookies = request.cookies
            data = await request.form()
            if 'email' in data and 'password' in data and 'first_name' in data and 'last_name' in data:
                data_user = await ASYNC_SELECT("users", ["status"], w_s=True, w_c="email", w_d=data['email'])
                if len(data_user) != 0:
                    return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)
                else:
                    await ASYNC_INSERT("users", email=data['email'], password=data['password'], status=0, first_name=data['first_name'], last_name=data['last_name'])
                    hash_data = hash_g(f"{data['email']}_|||_{data['password']}")
                    r = RedirectResponse(f"/panel/user/index.html", headers={}, status_code=status.HTTP_302_FOUND)
                    r.set_cookie("SESSID", hash_data)
                    with global_lock:
                        redis_access.set(hash_data, "0")
                    return r
            else:
                return Response(status_code=403)

        except Exception:
            logger.error(f"{traceback.format_exc()}\nregister")
            print(traceback.format_exc())
            return Response(status_code=404)

#ADMIN-----------------------------------------------------------------------------------------------------------------------------------------------

    @app.get("/panel/admin/{path_var:path}")
    async def admin(path_var: str,request: Request):
        try:
            headers = dict(request.headers)
            host = headers.pop("host")
            cookies = request.cookies
            if "SESSID" in cookies:
                with global_lock:
                    sess_data = redis_access.get(cookies["SESSID"])
                if sess_data != "1":
                    return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)
            else:
                return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)
            page = safe_page(f'html/admin/{path_var or "index.html"}')
            if page is None:
                return Response(status_code=404)
            with open(page, 'rb') as f:
                content = f.read()
            return Response(content=content, media_type="text/html")

        except Exception:
            logger.error(f"{traceback.format_exc()}\nadmin")
            print(traceback.format_exc())
            return Response(status_code=404)

#USER------------------------------------------------------------------------------------------------------------------------------------------------

    @app.get("/panel/user/{path_var:path}")
    async def user(path_var: str,request: Request):
        try:
            headers = dict(request.headers)
            host = headers.pop("host")
            cookies = request.cookies
            if "SESSID" in cookies:
                with global_lock:
                    sess_data = redis_access.get(cookies["SESSID"])
                if sess_data != "0":
                    return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)
            else:
                return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)
            page = safe_page(f'html/user/{path_var or "index.html"}')
            if page is None:
                return Response(status_code=404)
            with open(page, 'rb') as f:
                content = f.read()
            return Response(content=content, media_type="text/html")

        except Exception:
            logger.error(f"{traceback.format_exc()}\nuser")
            print(traceback.format_exc())
            return Response(status_code=404)

#ALL-------------------------------------------------------------------------------------------------------------------------------------------------

    @app.get("/{path_var:path}")
    async def all(path_var: str, request: Request):
        try:
            headers = dict(request.headers)
            host = headers.pop("host")
            cookies = request.cookies
            if "SESSID" in cookies:
                with global_lock:
                    sess_data = redis_access.get(cookies["SESSID"])
                if sess_data == "0":
                    return RedirectResponse(f"/panel/user/index.html", headers={}, status_code=status.HTTP_302_FOUND)
                elif sess_data == "1":
                    return RedirectResponse(f"/panel/admin/index.html", headers={}, status_code=status.HTTP_302_FOUND)
                else:
                    return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)
            else:
                return RedirectResponse(f"/sign-login", headers={}, status_code=status.HTTP_302_FOUND)

        except Exception:
            logger.error(f"{traceback.format_exc()}\nall")
            print(traceback.format_exc())
            return Response(status_code=404)

except Exception:
    logger.error(f"{traceback.format_exc()}\nmain_main")
    print(traceback.format_exc())

if __name__ == "__main__":
    uvicorn.run("main_fastapi_angie:app", host=os.getenv("APP_HOST", "0.0.0.0"), port=8400, workers=4)
