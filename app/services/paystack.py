import httpx
import os
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("PAYSTACK_API_KEY")

URL = "https://api.paystack.co"


# initialising payment
async def initialise_payment(email: str, amount: int, reference:str):
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"} # the http request header, meta data about the request
    
    payload = {"email": email, "amount": amount, "reference": reference, "currency": "NGN"} # the actual request body, info that is carried with the request
    
    
# the http client that will create the http requests. make async so we don't block event loop
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(f"{URL}/transaction/initialize", headers = headers, json = payload) 
        response.raise_for_status() # checks the status code, raises any exception
        
        data = response.json() # converts json to dict
        
        if data["status"] != True: # respone .json has keys status, message and another dict "data", then data has auth url, access code and reference
            raise ValueError("Payment initialisation failed")
        
        # so we return that nested dict "data" which is the actual transaction data
        return data["data"]


async def verify_payment(reference: str):
        headers = {"Authorization": f"Bearer {API_KEY}"} # no need for content type
        
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(f"{URL}/transaction/verify/{reference}", headers= headers)
            response.raise_for_status()
            
            data = response.json()
            
            if data["status"] != True:
                raise ValueError("Payment verification failed") # this is the outer http status, once we're past this then we can start implementing logic for each transaction state
                
            return data["data"]
                
        