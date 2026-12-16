import { useContext, createContext, useEffect, useState } from "react";
import * as clerk from "@clerk/react";
import ClerkAuthProvider from "./ClerkAuthProvider";

const gateway = process.env.REACT_APP_ARGOV_IDENTITY === "gateway";
const Session = createContext(null);
const getToken = async () => "gateway";
const signOut = () => {
  window.location.replace("/identity/logout");
  return new Promise(() => {});
};
function Gateway({children}) {
  const [user,setUser]=useState(null);
  useEffect(()=>{
    let active=true;
    fetch("/api/me",{credentials:"same-origin",cache:"no-store"}).then(async r=>{
      if(!r.ok)throw Error();
      const data=await r.json();
      if(active)setUser(data.email||false);
    }).catch(()=>{if(active)setUser(false);});
    return ()=>{active=false;};
  },[]);
  if(user===null)return <p>Checking your organization sign-in…</p>;
  if(!user)return <p>Sign-in required. <a href="/identity/login">Continue with your organization</a></p>;
  return <Session.Provider value={{userId:user,isLoaded:true,isSignedIn:true,getToken}}>{children}</Session.Provider>;
}
function useGateway(){return useContext(Session);}
function useGatewayLogout(){return {signOut};}
function Continue(){return <a href="/">Open Studio</a>;}
export const useAuth=gateway?useGateway:clerk.useAuth;
export const useClerk=gateway?useGatewayLogout:clerk.useClerk;
export const SignIn=gateway?Continue:clerk.SignIn;
export const SignUp=gateway?Continue:clerk.SignUp;
export default gateway?Gateway:ClerkAuthProvider;
