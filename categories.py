"""
Business categories -> OpenStreetMap tag filters.
Every category maps to one or more official OSM tags, which is what makes the
results real, verifiable business listings instead of scraped guesses.
"""

CATEGORIES = [
    {
        "id": "all",
        "label": "All businesses (best contact coverage)",
        "group": "Recommended",
        "tags": [],
    },
    {
        "id": "restaurants",
        "label": "Restaurants, Cafés & Fast Food",
        "group": "Food & Hospitality",
        "tags": [("amenity", "restaurant"), ("amenity", "cafe"), ("amenity", "fast_food")],
    },
    {
        "id": "hotels",
        "label": "Hotels, Guest Houses & Hostels",
        "group": "Food & Hospitality",
        "tags": [("tourism", "hotel"), ("tourism", "guest_house"), ("tourism", "motel"), ("tourism", "hostel")],
    },
    {
        "id": "bakeries",
        "label": "Bakeries & Sweet Shops",
        "group": "Food & Hospitality",
        "tags": [("shop", "bakery"), ("shop", "confectionery"), ("shop", "pastry")],
    },
    {
        "id": "supermarkets",
        "label": "Supermarkets, Grocery & General Stores",
        "group": "Retail",
        "tags": [("shop", "supermarket"), ("shop", "convenience"), ("shop", "grocery"), ("shop", "general")],
    },
    {
        "id": "clothing",
        "label": "Clothing, Fashion & Boutiques",
        "group": "Retail",
        "tags": [("shop", "clothes"), ("shop", "boutique"), ("shop", "fashion"), ("shop", "shoes")],
    },
    {
        "id": "electronics",
        "label": "Electronics & Mobile Phone Shops",
        "group": "Retail",
        "tags": [("shop", "electronics"), ("shop", "mobile_phone"), ("shop", "computer")],
    },
    {
        "id": "furniture",
        "label": "Furniture & Home Decor",
        "group": "Retail",
        "tags": [("shop", "furniture"), ("shop", "interior_decoration"), ("shop", "houseware")],
    },
    {
        "id": "hardware",
        "label": "Hardware, Sanitary & Building Materials",
        "group": "Retail",
        "tags": [("shop", "hardware"), ("shop", "doityourself"), ("shop", "trade"), ("shop", "paint")],
    },
    {
        "id": "jewellers",
        "label": "Jewellers & Gold Shops",
        "group": "Retail",
        "tags": [("shop", "jewelry"), ("shop", "watches")],
    },
    {
        "id": "books",
        "label": "Bookshops & Stationery",
        "group": "Retail",
        "tags": [("shop", "books"), ("shop", "stationery"), ("shop", "copyshop")],
    },
    {
        "id": "realestate",
        "label": "Real Estate Agents & Property Dealers",
        "group": "Professional Services",
        "tags": [("office", "estate_agent"), ("office", "property_management")],
    },
    {
        "id": "lawyers",
        "label": "Law Firms & Legal Consultants",
        "group": "Professional Services",
        "tags": [("office", "lawyer"), ("office", "notary")],
    },
    {
        "id": "accountants",
        "label": "Accountants, Tax & Audit Firms",
        "group": "Professional Services",
        "tags": [("office", "accountant"), ("office", "tax_advisor")],
    },
    {
        "id": "insurance",
        "label": "Insurance Companies & Agents",
        "group": "Professional Services",
        "tags": [("office", "insurance"), ("office", "financial")],
    },
    {
        "id": "it_companies",
        "label": "IT & Software Companies",
        "group": "Professional Services",
        "tags": [("office", "it"), ("office", "company")],
    },
    {
        "id": "advertising",
        "label": "Advertising, Printing & Marketing Agencies",
        "group": "Professional Services",
        "tags": [("office", "advertising_agency"), ("shop", "printshop"), ("craft", "printer")],
    },
    {
        "id": "travel",
        "label": "Travel Agencies & Tour Operators",
        "group": "Professional Services",
        "tags": [("shop", "travel_agency"), ("office", "travel_agent"), ("tourism", "travel_agency")],
    },
    {
        "id": "architects",
        "label": "Architects & Engineering Consultants",
        "group": "Construction & Industry",
        "tags": [("office", "architect"), ("office", "engineer"), ("craft", "builder")],
    },
    {
        "id": "construction",
        "label": "Construction & Contracting Companies",
        "group": "Construction & Industry",
        "tags": [("office", "construction_company"), ("craft", "carpenter"), ("craft", "electrician"), ("craft", "plumber")],
    },
    {
        "id": "factories",
        "label": "Factories & Manufacturing Units",
        "group": "Construction & Industry",
        "tags": [("man_made", "works"), ("landuse", "industrial"), ("building", "industrial")],
    },
    {
        "id": "logistics",
        "label": "Logistics, Freight & Courier Services",
        "group": "Construction & Industry",
        "tags": [("office", "logistics"), ("amenity", "post_office"), ("shop", "storage_rental")],
    },
    {
        "id": "car_dealers",
        "label": "Car Dealers & Showrooms",
        "group": "Automotive",
        "tags": [("shop", "car"), ("shop", "motorcycle"), ("shop", "caravan")],
    },
    {
        "id": "car_repair",
        "label": "Car Repair, Service & Spare Parts",
        "group": "Automotive",
        "tags": [("shop", "car_repair"), ("shop", "car_parts"), ("shop", "tyres")],
    },
    {
        "id": "fuel",
        "label": "Petrol Pumps & Fuel Stations",
        "group": "Automotive",
        "tags": [("amenity", "fuel"), ("amenity", "charging_station")],
    },
    {
        "id": "dentists",
        "label": "Dentists & Dental Clinics",
        "group": "Health & Wellness",
        "tags": [("amenity", "dentist"), ("healthcare", "dentist")],
    },
    {
        "id": "clinics",
        "label": "Clinics, Doctors & Diagnostic Labs",
        "group": "Health & Wellness",
        "tags": [("amenity", "clinic"), ("amenity", "doctors"), ("healthcare", "laboratory"), ("amenity", "laboratory")],
    },
    {
        "id": "hospitals",
        "label": "Hospitals & Medical Centres",
        "group": "Health & Wellness",
        "tags": [("amenity", "hospital"), ("healthcare", "hospital")],
    },
    {
        "id": "pharmacies",
        "label": "Pharmacies & Medical Stores",
        "group": "Health & Wellness",
        "tags": [("amenity", "pharmacy"), ("shop", "chemist")],
    },
    {
        "id": "gyms",
        "label": "Gyms, Fitness Centres & Sports Clubs",
        "group": "Health & Wellness",
        "tags": [("leisure", "fitness_centre"), ("leisure", "sports_centre"), ("shop", "sports")],
    },
    {
        "id": "salons",
        "label": "Beauty Salons, Spas & Barbers",
        "group": "Health & Wellness",
        "tags": [("shop", "hairdresser"), ("shop", "beauty"), ("leisure", "spa"), ("shop", "massage")],
    },
    {
        "id": "opticians",
        "label": "Opticians & Eye Care",
        "group": "Health & Wellness",
        "tags": [("shop", "optician"), ("amenity", "optician")],
    },
    {
        "id": "schools",
        "label": "Schools, Academies & Tuition Centres",
        "group": "Education",
        "tags": [("amenity", "school"), ("amenity", "language_school"), ("amenity", "music_school"), ("office", "educational_institution")],
    },
    {
        "id": "universities",
        "label": "Universities, Colleges & Institutes",
        "group": "Education",
        "tags": [("amenity", "university"), ("amenity", "college"), ("amenity", "driving_school")],
    },
    {
        "id": "banks",
        "label": "Banks & Money Exchange",
        "group": "Finance",
        "tags": [("amenity", "bank"), ("amenity", "bureau_de_change"), ("amenity", "atm")],
    },
    {
        "id": "photographers",
        "label": "Photographers & Studios",
        "group": "Creative & Trade",
        "tags": [("craft", "photographer"), ("shop", "photo"), ("craft", "photographic_laboratory")],
    },
    {
        "id": "laundry",
        "label": "Laundry & Dry Cleaning",
        "group": "Creative & Trade",
        "tags": [("shop", "laundry"), ("shop", "dry_cleaning"), ("shop", "tailor")],
    },
    {
        "id": "events",
        "label": "Event Planners, Banquet Halls & Caterers",
        "group": "Creative & Trade",
        "tags": [("amenity", "events_venue"), ("amenity", "conference_centre"), ("shop", "party"), ("craft", "caterer")],
    },
]

CATEGORY_BY_ID = {c["id"]: c for c in CATEGORIES}

# Popular starting points for the city picker (user can search any city worldwide).
POPULAR_CITIES = [
    {"name": "Multan", "country": "Pakistan"},
    {"name": "Lahore", "country": "Pakistan"},
    {"name": "Karachi", "country": "Pakistan"},
    {"name": "Islamabad", "country": "Pakistan"},
    {"name": "Rawalpindi", "country": "Pakistan"},
    {"name": "Faisalabad", "country": "Pakistan"},
    {"name": "Peshawar", "country": "Pakistan"},
    {"name": "Quetta", "country": "Pakistan"},
    {"name": "Gujranwala", "country": "Pakistan"},
    {"name": "Sialkot", "country": "Pakistan"},
    {"name": "Dubai", "country": "United Arab Emirates"},
    {"name": "Riyadh", "country": "Saudi Arabia"},
    {"name": "London", "country": "United Kingdom"},
    {"name": "New York", "country": "United States"},
    {"name": "Toronto", "country": "Canada"},
    {"name": "Sydney", "country": "Australia"},
]
