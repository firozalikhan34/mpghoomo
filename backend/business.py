"""Validate business catalogue entries before review or storage."""
import re
from datetime import date
from urllib.parse import urlsplit
from fastapi import HTTPException
BUSINESS_TYPES = ["Hotel","Resort","Homestay","Guest house","Hostel / Dharamshala","Farm stay","Restaurant","Cafe","Tea / snacks stall","Street food","Sweet shop / bakery","Local shop","Handloom / saree shop","Handicraft / artisan","Souvenir shop","Local produce shop","Local guide","Tour operator","Taxi / cab","Auto rickshaw","Bike / cycle rental","Boat operator","Adventure activity","Photography service","Wellness / spa","Cultural workshop","Other"]
LEGACY_TYPES = ["Food & tea", "Stay", "Shop & craft", "Guide & transport"]
STAY_TYPES = set(BUSINESS_TYPES[:6])
TRANSPORT_TYPES = {"Taxi / cab","Auto rickshaw","Bike / cycle rental","Boat operator"}
DATE_BOOKING_TYPES = STAY_TYPES | TRANSPORT_TYPES
def bad(message): raise HTTPException(422, message)
def text(value, limit):
    if not isinstance(value, str) or len(value.strip()) > limit: bad("Invalid catalogue text")
    return value.strip()
def offers(value):
    if not isinstance(value, list) or len(value)>50: bad("Maximum 50 catalogue entries")
    rows=[]; ids=set()
    for x in value:
        if not isinstance(x,dict) or set(x)-{"id","name","price","unit","quantity","capacity","description","available","variant","image","credit","license","available_from","available_until","bookable"}: bad("Invalid catalogue entry")
        key=x.get("id","")
        if not isinstance(key,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",key) or key in ids: bad("Invalid catalogue ID")
        ids.add(key)
        name=text(x.get("name",""),100); price=text(x.get("price",""),12); unit=text(x.get("unit",""),40)
        if not name or (price and not re.fullmatch(r"\d{1,7}(?:\.\d{1,2})?",price)): bad("Invalid catalogue name or price")
        quantity=x.get("quantity"); capacity=x.get("capacity"); available=x.get("available",True)
        for n in [quantity,capacity]:
            if n is not None and (type(n) is not int or not 0<=n<=99999): bad("Invalid quantity or capacity")
        bookable=x.get("bookable",False)
        if type(available) is not bool or type(bookable) is not bool: bad("Invalid availability")
        if bookable and (not quantity or not price or float(price)<=0 or unit.lower() not in {"per night","per day"}): bad("Bookable offers require stock, price and per night/day unit")
        variant=text(x.get("variant",""),160);image=text(x.get("image",""),800);credit=text(x.get("credit",""),160);license=text(x.get("license",""),160)
        if image:
            if not re.fullmatch(r"/api/v1/media/[a-f0-9]{32}",image):
                try:
                    u=urlsplit(image)
                    if u.scheme!="https" or not u.hostname or u.username or u.password or any(c.isspace() for c in image): raise ValueError()
                except ValueError: bad("Use an uploaded business photo or an HTTPS offer photo URL")
            if not credit or not license or re.search(r"unknown|pending|not confirmed",license,re.I): bad("Offer photo rights and credit required")
        start=text(x.get("available_from",""),10);end=text(x.get("available_until",""),10)
        try:
            if start: date.fromisoformat(start)
            if end: date.fromisoformat(end)
            if start and end and start>end: raise ValueError()
        except ValueError: bad("Invalid availability dates")
        rows.append({"bookable":bookable,"variant":variant,"image":image,"credit":credit,"license":license,"available_from":start,"available_until":end,"id":key,"name":name,"price":price,"unit":unit,"quantity":quantity,"capacity":capacity,"description":text(x.get("description",""),600),"available":available})
    return rows
