"""Identity gateway adapter for a trusted upstream identity provider."""
import hashlib
import os

import jwt
from fastapi import HTTPException


def session(token):
    try:
        issuer, audience = os.environ["ARGOV_ISSUER"], os.environ["ARGOV_AUDIENCE"]
        if not issuer.startswith("https://") or not audience:
            raise ValueError
        claims = jwt.decode(token, os.environ["ARGOV_GATEWAY_PUBLIC_KEY"], algorithms=["RS256"],
                            issuer=issuer, audience=audience, options={"require":["iss","aud","sub","sid","email","iat","exp"]})
        if (claims.get("email_verified") is not True or int(claims["exp"])-int(claims["iat"]) > 300
                or not all(isinstance(claims[k], str) and claims[k].strip() for k in ("sub","sid","email"))):
            raise ValueError
        uid = "gateway_"+hashlib.sha256((issuer+"\0"+claims["sub"]).encode()).hexdigest()
        return {"user_id":uid, "session_id":claims["sid"], "gateway_email":claims["email"].strip().lower()}
    except (jwt.PyJWTError, ValueError, KeyError, TypeError, OverflowError):
        raise HTTPException(status_code=401, detail="Verified gateway session required.") from None
