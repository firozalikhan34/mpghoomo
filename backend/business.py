"""Validate business catalogue entries before review or storage."""
import re
from fastapi import HTTPException
BUSINESS_TYPES = ["Hotel","Resort","Homestay","Guest house","Hostel / Dharamshala","Farm stay","Restaurant","Cafe","Tea / snacks stall","Street food","Sweet shop / bakery","Local shop","Handloom / saree shop","Handicraft / artisan","Souvenir shop","Local produce shop","Local guide","Tour operator","Taxi / cab","Auto rickshaw","Bike / cycle rental","Boat operator","Adventure activity","Photography service","Wellness / spa","Cultural workshop","Other"]
LEGACY_TYPES = ["Food & tea", "Stay", "Shop & craft", "Guide & transport"]
def bad(message): raise HTTPException(422, message)
def text(value, limit):
    if not isinstance(value, str) or len(value.strip()) > limit: bad("Invalid catalogue text")
    return value.strip()
def offers(value):
    if not isinstance(value, list) or len(value)>50: bad("Maximum 50 catalogue entries")
    rows=[]; ids=set()
    for x in value:
        if not isinstance(x,dict) or set(x)-{"id","name","price","unit","quantity","capacity","description","available"}: bad("Invalid catalogue entry")
        key=x.get("id","")
        if not isinstance(key,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",key) or key in ids: bad("Invalid catalogue ID")
        ids.add(key)
        name=text(x.get("name",""),100); price=text(x.get("price",""),12); unit=text(x.get("unit",""),40)
        if not name or (price and not re.fullmatch(r"\d{1,7}(?:\.\d{1,2})?",price)): bad("Invalid catalogue name or price")
        quantity=x.get("quantity"); capacity=x.get("capacity"); available=x.get("available",True)
        for n in [quantity,capacity]:
            if n is not None and (type(n) is not int or not 0<=n<=99999): bad("Invalid quantity or capacity")
        if type(available) is not bool: bad("Invalid availability")
        rows.append({"id":key,"name":name,"price":price,"unit":unit,"quantity":quantity,"capacity":capacity,"description":text(x.get("description",""),600),"available":available})
    return rows
