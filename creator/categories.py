"""Word classes for conservative clue phrasing, never a source of answers."""

# Restrict type substitution to known classes. A location label from an
# automatic tagger alone can also be a team, device brand or surname.
COUNTRIES = frozenset(
    """
Afghanistan Albania Algeria Angola Argentina Armenia Australia Austria Azerbaijan Bahrain
Bangladesh Belarus Belgium Bhutan Bolivia Brazil Bulgaria Cambodia Cameroon Canada Chile
China Colombia Congo Croatia Cuba Cyprus Denmark Ecuador Egypt England Estonia Ethiopia Fiji
Finland France Georgia Germany Ghana Greece Haiti Hungary Iceland Indonesia Iran Iraq Ireland
Israel Italy Jamaica Japan Jordan Kazakhstan Kenya Kuwait Lebanon Libya Lithuania Malaysia
Maldives Malta Mauritius Mexico Mongolia Morocco Myanmar Namibia Nepal Netherlands Nigeria
Norway Oman Pakistan Paraguay Peru Poland Portugal Qatar Romania Russia Rwanda Scotland
Senegal Serbia Singapore Slovakia Slovenia Somalia Spain Sudan Sweden Switzerland Syria
Taiwan Thailand Tunisia Turkey Uganda Ukraine Uruguay Uzbekistan Venezuela Vietnam Wales
Yemen Zambia Zimbabwe
""".upper().split()
)
CITIES = frozenset(
    """
Agra Ahmedabad Bengaluru Bangalore Bhopal Bhubaneswar Chandigarh Chennai Coimbatore
Delhi Dharamsala Hyderabad Indore Jaipur Kochi Kolkata Lucknow Madurai Mangaluru Meerut
Mumbai Mysuru Nagpur Noida Patna Pune Ranchi Srinagar Surat Vadodara Varanasi Vijayawada
Adelaide Auckland Beijing Berlin Brisbane Brussels Chicago Colombo Dhaka Dubai Durban
Karachi Lahore Lisbon London Madrid Manchester Melbourne Moscow Nairobi Paris Rome Seoul
Sydney Tokyo Vienna Wuhan
""".upper().split()
)
STATES = frozenset(
    """
Assam Bihar Goa Gujarat Haryana Jharkhand Karnataka Kerala Keralam Manipur Meghalaya
Mizoram Nagaland Odisha Punjab Rajasthan Sikkim Telangana Tripura
""".upper().split()
)
BUSINESSES = frozenset(
    """
Adobe AirAsia Airbus Alphabet Amazon AMD Anthropic Apple Asus Audi Axis Bank Barclays
Boeing Bosch Canon Cisco Dell Disney Ericsson Ford Google Honda HSBC HTC Huawei Hyundai
IBM IKEA IndiGo Infosys Intel Jio Kia Lenovo LG Mahindra Maruti Mastercard Mercedes Meta
Microsoft Motorola Netflix Nvidia Ola OnePlus OpenAI Oppo Oracle Panasonic PepsiCo Pfizer
Qualcomm Realme Reliance Renault Samsung SAP Sony SpaceX Spotify Tata TCS Tesla TikTok
Toyota Uber Unilever Vivo Vodafone Walmart Wipro Xiaomi Yahoo YouTube Zomato
""".upper().split()
)
CLUBS = frozenset(
    """
Arsenal Barcelona Chelsea Liverpool Celtic Tottenham Juventus Napoli Dortmund Bayern Leipzig
Raptors Lakers Wizards Bulls Celtics Rockets Warriors Pacers Clippers Hornets Kings Cavaliers
Spurs Thunder Nuggets Padres Phillies Yankees Dodgers Packers Jets Eagles Chiefs Bengals
Patriots Falcons Cowboys Lions Vikings Broncos Titans Strikers Stars Hurricanes Renegades
""".upper().split()
)
