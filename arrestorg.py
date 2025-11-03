import bs4, cloudscraper, random

class arrestorg():
    def __init__(self, debug=False):
        self.debug = debug
        self.state = ""
        self.arrestsession = cloudscraper.create_scraper(
            browser={
                'browser': 'firefox',
                'platform': 'windows',
                'mobile': False
            }
        )
        headers = self.GetHeaders()
        self.page = self.arrestsession.get("https://arrests.org/", headers=headers)
        if self.debug:
            print(f"[DEBUG] __init__ request to https://arrests.org/ - Status: {self.page.status_code}")

    def RandomAgent(self):
        agents_list = []
        with open("useragents.txt", "r") as f:
            for l in f:
                l = l.strip()
                if l:
                    agents_list.append(l)
        return random.choice(agents_list)
    
    def GetHeaders(self, referer=None):
        """Generate browser-like headers to avoid being blocked"""
        headers = {
            'User-Agent': self.RandomAgent(),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0',
        }
        if referer:
            headers['Referer'] = referer
            headers['Sec-Fetch-Site'] = 'same-origin'
        return headers

    def GetArrest(self, profilelink):
        headers = self.GetHeaders(referer=self.state)
        arrestpage = self.arrestsession.get(profilelink, headers=headers)
        if self.debug:
            print(f"[DEBUG] GetArrest request to {profilelink} - Status: {arrestpage.status_code}")
        #get the page in sessions
        arrestsoup = bs4.BeautifulSoup(arrestpage.text, "lxml")
        info = arrestsoup.find("div", { "class" : "info" })
        firstsec = info.find("div", {"class" : "section-content"})
        secondsec = info.find("div", {"class" : "section-content personal-information"})
        chargessec = arrestsoup.find("div", {"class" : "section-content charges"})
        arrestinfo = {}
        arrestinfo["arrest_url"] = profilelink
        arrestinfo["charges"] = []
        
        # Extract mugshot images
        # Try multiple possible locations for the image
        mugshot_full = None
        mugshot_thumbnail = None
        
        # Method 1: Look for image in the picture div
        picture_div = arrestsoup.find("div", {"class": "picture"})
        if picture_div:
            img_tag = picture_div.find("img")
            if img_tag and img_tag.get("src"):
                mugshot_full = img_tag.get("src")
                mugshot_thumbnail = img_tag.get("src")
        
        # Method 2: Look for any img with mugshots in the URL
        if not mugshot_full:
            for img in arrestsoup.find_all("img"):
                src = img.get("src", "")
                if "mugshots" in src or "arrests.org" in src:
                    mugshot_full = src
                    # Try to find thumbnail version
                    mugshot_thumbnail = src.replace("/mugshots/", "/thumbnails/")
                    break
        
        arrestinfo["mugshot_full"] = mugshot_full
        arrestinfo["mugshot_thumbnail"] = mugshot_thumbnail
        
        if self.debug:
            print(f"[DEBUG] Found picture_div: {picture_div is not None}")
            print(f"[DEBUG] Mugshot full: {mugshot_full}")
            print(f"[DEBUG] Mugshot thumbnail: {mugshot_thumbnail}")
        
        charges = []
        descriptions = []

        for i in firstsec.find_all("div"):
            i = i.text.replace("\n", " ").replace(": ", ":").split(":")
            if(i[0] == "Time"):
                k = i
                i = []
                i.append("Time")
                i.append(k[1] + ":" + k[2])
            arrestinfo[i[0]] = i[1]

        for i in secondsec.find_all("div"):
            i = i.text.replace("\n", " ").replace(": ", ":").split(":")
            arrestinfo[i[0]] = i[1]

        for charge in chargessec.find_all("div"):
            if(charge.attrs == {'class': ['charge-title']}):
                charges.append(charge.text)
            elif(charge.attrs == {'class': ['charge-description']}):
                descriptions.append(charge.text)

        inc = -1
        for charge in charges:
            inc += 1
            chargedict = {}
            chargedict["charge"] = charge
            chargedict["description"] = descriptions[inc]
            arrestinfo["charges"].append(chargedict)
        return arrestinfo
    
    def GetListOfArrests(self):
        #TODO:make this get arrest info from the results page
        if self.debug:
            print(f"[DEBUG] Response encoding: {self.page.encoding}")
            print(f"[DEBUG] Response headers: {self.page.headers.get('Content-Encoding', 'none')}")
        
        # Use .text instead of .content to get decoded text
        pagesoup = bs4.BeautifulSoup(self.page.text, "lxml")
        
        if self.debug:
            print(f"[DEBUG] Page text length: {len(self.page.text)} chars")
            # Save HTML for debugging
            with open("debug_response.html", "w", encoding="utf-8") as f:
                f.write(self.page.text)
            print(f"[DEBUG] Saved response to debug_response.html")
        
        searchresultsoup = bs4.BeautifulSoup(str(pagesoup.find("div", { "class" : "search-results" })), "lxml")
        failedsearchtest = pagesoup.find("h2", { "class" : "search-failed" })
        faileddatatest = pagesoup.text.strip()
        
        if self.debug:
            print(f"[DEBUG] Failed search test: {failedsearchtest}")
            print(f"[DEBUG] Parsed text length: {len(faileddatatest)}")
            print(f"[DEBUG] First 200 chars of page: {faileddatatest[:200]}")
            print(f"[DEBUG] Page title: {pagesoup.find('title')}")
        if(failedsearchtest is not None or faileddatatest == 'database error' or faileddatatest == ""):
            if(failedsearchtest is not None):
                raise Exception("No results")
            if(faileddatatest == 'database error' or faileddatatest == ""):
                raise Exception("server returned nothing")
        arrests = []
        for arrest in searchresultsoup.find_all("div", { "class" : "profile-card" }, "lxml"):
            thissoup = bs4.BeautifulSoup(str(arrest), "lxml")
            profilelink = self.state + thissoup.find("a")["data-src"]
            arrests.append(profilelink)
        return arrests

    def SearchState(self, fname=None, lname=None, page=None, resultsperpage=None, partialmatch=True):
        ua = {'User-Agent': self.RandomAgent()}
        params = {}
        if(fname is None):
            pass
        elif(not(isinstance(fname, str))):
            raise TypeError("first name must be str")
        else:
            params["fname"] = fname
        if(lname is None):
            pass
        elif(not(isinstance(lname, str))):
            raise TypeError("last name must be str")
        else:
            params["lname"] = lname
        if(page is None):
            params["page"] = "1"
        elif(not(isinstance(page, int))):
            raise TypeError("page must be int")
        else:
            params["page"] = str(page)
        if(resultsperpage is None):
            params["results"] = "18"
        elif(not(isinstance(resultsperpage, int))):
            raise TypeError("resultsperpage must be int")
        else:
            params["results"] = str(resultsperpage)
        if(not(isinstance(partialmatch, bool))):
            raise TypeError("partial match must be bool")
        else:
            params["fpartial"] = str(partialmatch)

        search_url = self.state+"search.php"
        headers = self.GetHeaders(referer=self.state)
        self.page = self.arrestsession.get(search_url, headers=headers, params=params)
        if self.debug:
            print(f"[DEBUG] SearchState request to {search_url} - Status: {self.page.status_code}")
            print(f"[DEBUG] SearchState params: {params}")
            print(f"[DEBUG] SearchState final URL: {self.page.url}")
        return self.GetListOfArrests()

    def statesf(self):
        return ['alabama', 'alaska', 'arizona', 'arkansas', 'california', 'colorado', 'connecticut', 'delaware', 'district of columbia', 'florida', 'georgia', 'hawaii', 'idaho', 'illinois', 'indiana', 'iowa', 'kansas', 'kentucky', 'louisiana', 'maine', 'maryland', 'massachusetts', 'michigan', 'minnesota', 'mississippi', 'missouri', 'montana', 'nebraska', 'nevada', 'new hampshire', 'new jersey', 'new mexico', 'new york', 'north carolina', 'north dakota', 'ohio', 'oklahoma', 'oregon', 'pennsylvania', 'rhode island', 'south carolina', 'south dakota', 'tennessee', 'texas', 'utah', 'vermont', 'virginia', 'washington', 'west virginia', 'wisconsin', 'wyoming']
    def statess(self):
        return ['ak', 'al', 'ar', 'az', 'ca', 'co', 'ct', 'dc', 'de', 'fl', 'ga', 'hi', 'ia', 'id', 'il', 'in', 'ks', 'ky', 'la', 'ma', 'md', 'me', 'mi', 'mn', 'mo', 'ms', 'mt', 'nc', 'nd', 'ne', 'nh', 'nj', 'nm', 'nv', 'ny', 'oh', 'ok', 'or', 'pa', 'ri', 'sc', 'sd', 'tn', 'tx', 'ut', 'va', 'vt', 'wa', 'wi', 'wv', 'wy']
   
    def SetState(self, state):
        self.pagenumber=1
        if(state.lower() in self.statesf() or state.lower() in self.statess()):
            try:
                link = 'https://'+ state.replace(" ", "") +'.arrests.org/'
                headers = self.GetHeaders(referer='https://arrests.org/')
                self.page = self.arrestsession.get(link, headers=headers)
                if self.debug:
                    print(f"[DEBUG] SetState request to {link} - Status: {self.page.status_code}")
                self.state = link
            except:
                raise ConnectionError(state + ' isnt compatible, check https://arrests.org for compatible states')
        else:
            raise ValueError(state + " isnt a state")
        return self.GetListOfArrests()
    
    def SaveFullStateSearch(self, headers, storelocation):
        page = None
        resultsperpage = 56
        statess = self.statess()
        #self.SearchState(headers)


