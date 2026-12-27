#! python
# -*- coding: utf-8 -*-

"""
################################################################################
#
# processLog.py
#
#      process the www.geocaching.com logs for a given geocacher
#      generate a summary in XML format
#
# Copyright GarenKreiz at  geocaching.com or on  YouTube
# Auteur    GarenKreiz sur geocaching.com ou sur YouTube
#
# Licence:
#   This program is free software: you can redistribute it and/or modify
#   it under the terms of the GNU General Public License as published by
#   the Free Software Foundation, either version 3 of the License, or
#   (at your option) any later version.
#
#   This program is distributed in the hope that it will be useful,
#   but WITHOUT ANY WARRANTY; without even the implied warranty of
#   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#   GNU General Public License for more details.
#
#   You should have received a copy of the GNU General Public License
#   along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
"""

import re
import os
import sys
import json
import time
import codecs
import locale
import shutil
import urllib
from html import unescape

locale.setlocale(locale.LC_ALL, '')

try:
    import urllib.request as Request
    from http.cookiejar import CookieJar
    Parse = urllib.parse
    version = 3
except ImportError:
    import urllib2 as Request
    from cookielib import CookieJar
    Parse = urllib
    version = 2

# default title and description of the logbook (should be in logbook_header.xml)
bookTitle = u"""<title>Titre à parametrer<br/> Customizable title</title>"""
bookDescription = u"""<description>Description du journal - Logbook description - Fichier à modifier : logbook_header.xml - Modify file : logbook_header.xml</description>"""
class Logbook(object):
    """
    Logbook : generate a list of logs with images for a geocacher's list, for the logs on a specific cache or the logs of a trackable
    """
    # directories to save logs (different for TB to avoid conflicts
    dirLog = { 'C': 'Logs', 'L': 'Logs', 'T':'LogsTB'}
    # urls for different types of logs
    urlsLogs = { 'C': 'seek', 'L': 'seek', 'T': 'track'}
    # urls for caches, cachers and trackables
    urls = { 'C': 'profile?guid=', 'L': 'geocache/', 'T': 'track/details.aspx?guid='}

    def __init__(self,
                 verbose=True, warnings=False, startDate=None, endDate=None, refresh=False, excluded=[], included=[],
                 user = None, password = None):

        self.verbose = verbose
        self.warnings = warnings
        self.startDate = startDate
        self.endDate = endDate
        self.refresh = refresh
        self.excluded = excluded
        self.included = included

        self.nDates = 0          # number of processed dates
        self.nLogs = 0           # number of processed logs
        self.allLogs = 0

        self.days = {}           # dictionary of logs by date
        self.processedLogs = []  # list of processed logs to avoid duplicates

        self.urlOpener = None

        self.user = user
        self.password = password
        print("User: ", user)

    def login(self):

        if self.urlOpener:
            return

        cookieJar = CookieJar()
        self.urlOpener = Request.build_opener(
            Request.HTTPRedirectHandler(),
            Request.HTTPHandler(debuglevel = 0),
            Request.HTTPSHandler(debuglevel = 0),
            Request.HTTPCookieProcessor(cookieJar)
            )

        self.urlOpener.addheaders = [
            ('User-agent', ('Mozilla/4.0 (compatible; MSIE 6.0; '
                            'Windows NT 5.2; .NET CLR 1.1.4322)'))
            ]

        response = self.urlOpener.open('https://www.geocaching.com/account/signin')
        data = response.read().decode('utf8')
        f = codecs.open("geocaching_signin.html", "w", "utf-8")
        f.write(data)
        f.close()

        requestVerificationToken = re.search('"__RequestVerificationToken" type="hidden" value="([^"]*)"',data,re.S).group(1)

        form = { '__RequestVerificationToken' : requestVerificationToken,
                 'ReturnUrl' : 'https://www.geocaching.com/my/default.aspx',
                 'UsernameOrEmail' : self.user,
                 'Password' : self.password }

        login_data = Parse.urlencode(form).encode('utf-8')

        r2 = self.urlOpener.open('https://www.geocaching.com/account/signin', login_data)

        f = codecs.open("geocaching_login.html", "w", "utf-8")
        f.write(r2.read().decode('utf-8'))
        f.close()

    def getAllLogs(self, natureLog='L', idTrackable=None):
        """
        get all logs for a geocacher from www.geocaching.com
        """

        tmpFileRoot = "geocaching_logs_tmp"

        if natureLog == 'C':
            url = 'https://www.geocaching.com/my/logs.aspx?s=1'
        elif natureLog == 'L':
            url = 'https://www.geocaching.com/my/logs.aspx?s=1'
        else:
            url = 'https://www.geocaching.com/track/details.aspx?guid=%s'%idTrackable

        print("Fetching logs", url)
        try:
            import os.path
            if True or not os.path.isfile(f"{tmpFileRoot}_1.html"):
                self.login()
                response = self.urlOpener.open(url)
                dataLogs = response.read().decode('utf-8')

                f = codecs.open(f"{tmpFileRoot}_1.html", "w", "utf-8")
                f.write(dataLogs)
                f.close()
            else:
                with codecs.open(f"{tmpFileRoot}_1.html", "r", "utf-8") as f:
                    dataLogs = f.read()

            viewstate = re.search('"__VIEWSTATE" value="([^"]*)"',dataLogs,re.S).group(1)
            viewstateGenerator = re.search('"__VIEWSTATEGENERATOR" value="([^"]*)"',dataLogs,re.S).group(1)
            logsNumber = re.search('<td class="PageBuilderWidget"><span>[^<]+<b>([0-9]+)</b>',dataLogs,re.S).group(1)
            pagesNumber = (int(logsNumber) // 20) + 1
            print ("Number of logs:", logsNumber, " pages:", pagesNumber)
            self.parseHTMLLogs(f"{tmpFileRoot}_1.html")

            for p in range(2, pagesNumber+1):
                if not os.path.isfile(f"{tmpFileRoot}_{p}.html") or p % 10 == 1:
                    print ("Fetching page %d of logs"%p)
                    if p % 10 == 1:
                        print ("Waiting 10 seconds to avoid being blocked by geocaching.com for too many requests")
                        time.sleep(10)
                        target = 'ctl00$ContentBody$pgrBottom$ctl06'
                    else:
                        target = 'ctl00$ContentBody$pgrTop$lbGoToPage_%d'%p
                    form = { '__EVENTTARGET' : target,
                            '__EVENTARGUMENT' : '',
                            '__VIEWSTATE' : viewstate,
                            '__VIEWSTATEGENERATOR' : viewstateGenerator
                            }
                    post_data = Parse.urlencode(form).encode('utf-8')
                    self.login()
                    response = self.urlOpener.open('https://www.geocaching.com/my/logs.aspx?s=1', post_data)

                    dataLogs = response.read().decode('utf-8')
                    f = codecs.open(f"{tmpFileRoot}_{p}.html", "w", "utf-8")
                    f.write(dataLogs)
                    f.close()
                    viewstate = re.search('"__VIEWSTATE" value="([^"]*)"',dataLogs,re.S).group(1)
                    time.sleep(6) # avoid being blocked by geocaching.com for too many requests
                dateLog = self.parseHTMLLogs(f"{tmpFileRoot}_{p}.html")
                if dateLog and self.startDate and dateLog < self.startDate:
                    print("Logs are older than start date, stopping")
                    break
        except (Request.HTTPError, Request.URLError) as msg:
            print("Error accessing logs", msg)
            return

    def getLog(self, dateLog, idLog, idCache, titleCache, typeLog, natureLog):
        dirLog = Logbook.dirLog[natureLog] + '/_%s_/'%idLog[-1]
        if not os.path.isfile(dirLog+idLog) or self.refresh:
            if not os.path.isdir(dirLog):
                print("Creating directory "+dirLog)
                os.makedirs(dirLog)
            url = 'https://www.geocaching.com/live/log/'+idLog
            print("Fetching log", url)
            try:
                self.login()
                response = self.urlOpener.open(url)
                dataLog = response.read().decode('utf-8')
                # 2023/11 : log information is stored in a json structure of the webpage
                jsonStart = dataLog.find('application/json">')+len('application/json">')
                jsonEnd = dataLog.find('</script',jsonStart)
                print("Saving log file "+idLog)
                jsonString = dataLog[jsonStart:jsonEnd]
                dataLog = jsonString
                jsonData = json.loads(jsonString)
                # clean json data to save in file to reduce size
                keysSaved = ['logText','logDate','geocache','guid', 'images']
                propsData = {k: v for k, v in jsonData['props']['pageProps'].items() if k in keysSaved}
                jsonData['props']['pageProps'] = propsData
                with codecs.open(dirLog+idLog, 'w', 'utf-8') as fw:
                    fw.write(json.dumps(jsonData, indent=1, sort_keys=False))
            except (Request.HTTPError, Request.URLError) as msg:
                print("Error accessing log "+idLog, msg)
                return
        else:
            with codecs.open(dirLog+idLog, 'r', 'utf-8') as fr:
                dataLog = fr.read()
        return self.parseLog(dataLog, dateLog, idLog, idCache, titleCache, typeLog)

    def parseLog(self, dataLog, dateLog, idLog, idCache, titleCache, typeLog):
        """
        analyses the HtML content of a log page from the geocaching.com web site
        """

        text = ''
        listeImages = []
        jsonData = {}

        if self.natureLog == 'T' and 'cache_details.aspx' in dataLog:
            # adding the name of the cache where the trackable is, if present in the log
            titleTb = re.search('cache_details.aspx\\?guid=([^>]*)">(.*?)</a>', dataLog, re.S).group(2)
            titleCache = titleCache + ' @ ' + titleTb

        if '_LogText">' in dataLog:
            text = re.search('_LogText">(.*?)</span>', dataLog, re.S).group(1)
            text = re.sub('src="/images/', 'src="https://www.geocaching.com/images/', text)
            text = re.sub('(\n|\r)', '', text)
        elif 'logText' in dataLog:
            jsonData = json.loads(dataLog)
            text=jsonData['props']['pageProps']['logText']
            text = re.sub('\n', '</p><p>', text)
            text = re.sub('\r', '', text)
        else:
            print("!!!! Log unavailable", idLog)
        if 'LogBookPanel1_GalleryList' in dataLog: #if Additional images
            tagTable = re.search('<table id="ctl00_ContentBody_LogBookPanel1_GalleryList(.*?)</table>',dataLog, re.S).group(0)
            title = re.findall('<img alt=\'(.*?)\' src', tagTable, re.S)
            title = [re.sub(' log image', "", result) for result in title]
            url = re.findall('src="(.*?)" />', tagTable, re.S)
            url = [re.sub('log/.*/', "log/display/", result) for result in url] # normalize form : https://img.geocaching.com/cache/log/display/*.jpg
            for index, tag in enumerate(url):
                panora = self.__isPanorama(title[index])
                listeImages.append((url[index], title[index], panora))
        elif 'LogBookPanel1_ImageMain' in dataLog: #if single images
            urlTitle = re.search('id="ctl00_ContentBody_LogBookPanel1_ImageMain(.*?)href="(.*?)" target(.*?)span class="logimg-caption">(.*?)</span><span>',dataLog, re.S)
            panora = self.__isPanorama(urlTitle.group(4))
            listeImages.append((urlTitle.group(2), urlTitle.group(4), panora))
        elif 'logText' in dataLog and jsonData['props']['pageProps']['images']:
            jsonImages = jsonData['props']['pageProps']['images']
            for image in jsonImages:
                panora = self.__isPanorama(image['name'])
                url = re.sub('com/','com/log/display/',image['url'])
                listeImages.append((url,image['name'],panora))
        elif self.warnings:
            self.__noImageMessage(idLog, dateLog, titleCache, typeLog)

        return (titleCache,text,listeImages)

    def outputLog(self, dateLog, idLog, idCache, titleCache, typeLog, natureLog,textLog, listeImages):
        """
        write an entry in the XML file for a log, with the text and the list of images
        """

        self.fXML.write('<post>%s | https://www.geocaching.com/%s%s |'%(titleCache, Logbook.urls[natureLog], idCache))
        if idLog[0:2] == 'GL':
            self.fXML.write('%s | https://www.geocaching.com/live/log/%s</post>\n'%(typeLog, idLog))
        else:
            self.fXML.write('%s | https://www.geocaching.com/seek/log.aspx?LUID=%s</post>\n'%(typeLog, idLog))
        textLog = re.sub('\n','</p><p>',textLog)
        self.fXML.write('<text><p>%s</p></text>\n'%textLog)

        # listeImages.sort(key=lambda e: e[2]) # panoramas are displayed after the other images - sort by field panora

        for (img, caption, panora) in listeImages:
            typeImage = ('pano' if panora else 'image')
            # at this point, no information is available on the size of image
            # assume a standard format 640x480 (nostalgia of the 80's?)
            if typeImage == 'pano':
                img = re.sub('/display/', '/', img)
            self.fXML.write("<%s>%s<height>480</height><width>640</width><comment>%s</comment></%s>\n"%(typeImage, img, caption, typeImage))

    # images with "panorama" or "panoramique" in the caption are supposed to be wide pictures
    def __isPanorama(self, title):
        return (True if re.search('panoram', title, re.IGNORECASE) else False)

    def __keepLog(self, typeLog, dateLog):
        """
        check if the log type is in the list of excluded or included logs
        """
        keepLog = True

        # keeping the logs that are not excluded by -x option
        # ex : -x Write for Write note or -x Found for Found it - etc.
        if self.excluded:
            keepLog = keepLog and (False if len([excluded for excluded in self.excluded if excluded.lower() in typeLog.lower()]) else True)

        # keeping the logs that are included by -i option
        # ex: -i favorite for favorited caches
        if self.included:
            keepLog = keepLog and (True if len([included for included in self.included if included.lower() in typeLog.lower()]) else False)

        # check if date is in the correct interval
        keepLog = keepLog and (not self.startDate or dateLog >= self.startDate)
        keepLog = keepLog and (not self.endDate or dateLog <= self.endDate)

        return keepLog

    def __noImageMessage(self, idLog, dateLog, titleCache, typeLog):
        """
        display a message if a log has no image
        """

        try:
            print('!!!! Log without image %s %s %s >>> %s'%(idLog, dateLog, titleCache, typeLog))
        except:
            # Encoding exception
            try:
                print('!!!! Log without image %s %s %s >>> %s'%(idLog, dateLog, titleCache.encode('utf-8'), typeLog))
            except:
                # Python 2 exception
                print(('!!!! Log without image %s %s %s >>> %s'%(idLog, dateLog, titleCache, typeLog)).encode('utf-8'))

    def parseLogbook(self, logbookFile):
        """
        analyses the XML content of a previously generated log file
        """

        self.natureLog = 'L' # default value, will be changed if the logbook is for caches or trackables
        duplicatedLog = False

        with codecs.open(logbookFile, 'r', 'utf-8') as fIn:
            logbookData = fIn.readline()
            post = None
            idLog, idCache, titleCache, typeLog, natureLog, textLog, imagesList = None, None, None, None, None, None, []
            natureLog = 'L'
            while logbookData:
                logbookData = fIn.readline()
                if re.search('<(post|date)>', logbookData) and idLog:
                    self.allLogs += 1
                    if (self.__keepLog(typeLog, dateLog)
                        and
                        (not self.days.get(dateLog) or not (idLog, idCache, titleCache, typeLog, natureLog, textLog, imagesList) in self.days[dateLog])):
                        try:
                            self.days[dateLog].insert(0,(idLog, idCache, titleCache, typeLog, natureLog, textLog, imagesList))
                        except KeyError:
                            self.days[dateLog] = [(idLog, idCache, titleCache, typeLog, natureLog, textLog, imagesList)]
                        if not imagesList and self.warnings: self.__noImageMessage(idLog, dateLog, titleCache, typeLog)
                    if idLog not in self.processedLogs:
                        self.processedLogs.append(idLog)
                    else:
                        duplicatedLog = True
                    idLog = None
                if logbookData.find('<date>') > -1:
                    dateLog = re.search('<date>(.*)</date>', logbookData).group(1)
                    dateLog = self.__parseDate(dateLog)
                elif logbookData.find('<post>') > -1:
                    post = re.search('<post>(.*) \\| .*geocache/(.*) \\|(.*\\]) \\| .*live/log/(.*)</post>', logbookData)
                    (titleCache, idCache, typeLog, idLog) = post.groups()
                    imagesList = []
                elif logbookData.find('<text>') > -1:
                    try:
                        textLog = re.search('<text><p>(.*)</p></text>', logbookData).group(1)
                    except AttributeError:
                        print ("!!! Error parsing text of log %s"%logbookData)
                elif logbookData.find('<image>') > -1:
                    (image, comment) = re.search('<image>(.*)<height>.*</width><comment>(.*)</comment></image>', logbookData, re.S).groups()
                    imagesList.append((image, comment, self.__isPanorama(comment)))
                elif logbookData.find('<pano>') > -1:
                    (image, comment) = re.search('<pano>(.*)<height>.*</width><comment>(.*)</comment></pano>', logbookData, re.S).groups()
                    imagesList.append((image, comment, self.__isPanorama(comment)))
        return

    def parseHTMLLogs(self, fHTML):
        """
        analyse of the HTML page with all the logs of the geocacher
        local dump of the web page https://www.geocaching.com/my/logs.aspx?s=1
        """

        idLog = None
        dateLog = ""

        with codecs.open(fHTML, 'r', 'utf-8') as fIn:
            cacheData = fIn.read()

        # self.natureLog : C for caches, L for logs, T for trackables
        self.natureLog = 'C' if re.search('class="LogsTable',cacheData) else 'L' # T detected later

        if self.natureLog == 'C':
            self.bookTitle = re.search('og:title" content="([^"]*)"',cacheData).group(1)

        if self.natureLog == 'C':
            tagTable = re.search('<table[^>]* class="LogsTable[^>]*>(.*)</table>', cacheData, re.S|re.M).group(1)
        else:
            tagTable = re.search('<table class="Table">(.*)</table>', cacheData, re.S|re.M).group(1)
        tagTr = re.finditer('<tr(.*?)</tr>', tagTable, re.S)
        listTr = [result.group(1) for result in tagTr]
        for tr in listTr:
            td = re.finditer('<td[^>]*>(.*?)</td>', tr, re.S)
            listTd = [result.group(1) for result in td]
            if len(listTd) > 1 and re.search('doPostBack',listTd[1]):
                # end of the list of logs of the page, the last line is a menu to navigate among pages
                break

            imagesList = []
            if self.natureLog == 'C':
                # TODO : detect images
                if  len(listTd) == 0:
                    break
                divs = re.search('href="([^"]*")[^>]*>([^<]+)</a>.*title="(.+)" alt.*LogDate">(.+)</span>.*LogText">(.*)</div>.*href="/seek/log([^"]+")',listTd[0], re.S)
                if not divs:
                    break
                textLog = divs.group(5)
                textLog = re.sub('<div class="log-cta">.*','',textLog)      # clean text
                imgs = re.finditer('"(https://img.geocaching.com[^"]*)".*?quot;> *(.*?) *</span',textLog,re.S)
                textLog = re.sub('</div> *<div class="TableLogContent">.*','',textLog)
                dateLog = self.__normalizeDate(divs.group(4))
                typeLog = divs.group(3)
                typeCache = ''
                idCache = re.search('guid=(.*?)"', divs.group(1)).group(1)
                idLog = re.search('LUID=(.*?)"',divs.group(6)).group(1)
                titleCache =  divs.group(2)
                imagesList = [(result.group(1),result.group(2),self.__isPanorama(result.group(2))) for result in imgs]
            else:
                textLog = None
                dateLog = self.__normalizeDate(listTd[2].strip())
                typeLog = re.search('title="([^"]*)".*>', listTd[0]).group(1)
                if re.search('Favorited',listTd[1]):
                    typeLog = typeLog + ' [favorite]'
                self.natureLog = ('L' if listTd[3].find('geocache') > 1 else 'T') # C for Cache and T for trackable
                if self.natureLog == 'L':
                    idCache = re.search('geocache/(.*?)"', listTd[3]).group(1)
                else:
                    idCache = re.search('TB=(.*?)"', listTd[3]).group(1)
                typeCache = re.search('title="([^"]*)"', listTd[3]).group(1)
                idLog = re.search('live/log/(.*?)" target', listTd[5]).group(1)
                titleCache = re.search('</a> <a(.*)?\">(.*)</a>', listTd[3]).group(2).replace('</span>', '')

            if idLog in self.processedLogs:
                continue

            if (typeCache):
                typeLog += ' [%s]'%typeCache

            self.allLogs += 1

            if (not self.__keepLog(typeLog, dateLog)
                or not idLog
                or (self.days.get(dateLog) and (idLog, idCache, titleCache, typeLog, self.natureLog, textLog, imagesList) in self.days[dateLog])):
                idLog = None
                continue
            try:
                self.days[dateLog].append((idLog, idCache, titleCache, typeLog, self.natureLog, textLog, imagesList))
            except KeyError:
                self.days[dateLog] = [(idLog, idCache, titleCache, typeLog, self.natureLog, textLog, imagesList)]
            if self.verbose:
                try:
                    print("%s|%s|%s|%s|%s|%s"%(idLog, dateLog, idCache, titleCache, typeLog, self.natureLog))
                except:
                    print("%s|%s|%s|%s|%s|%s"%(idLog, dateLog, idCache, titleCache.encode('utf-8'), typeLog, self.natureLog))
        return dateLog

    def generateLogbook(self, fNameOutput="logbook.xml", keyword=None):
        """
        generate the XML file with all the logs, sorted by date
        """

        global bookTitle, bookDescription

        if keyword:
            keyword = keyword.casefold()

        def matches(text):
            # Keep words in separate paragraphs apart when stripping markup.
            text = re.sub(r'</p>\s*<p>|<br\s*/?>', ' ', text, flags=re.I)
            text = re.sub(r'<[^>]+>', '', text)
            return keyword in unescape(text).casefold()

        self.fXML = codecs.open(fNameOutput, "w", 'utf-8')

        headerFile = 'logbook_header.xml'
        if not os.path.exists(headerFile):
            shutil.copy(os.path.join(os.path.dirname(sys.argv[0]), headerFile), '.')

        if self.natureLog == 'C':
            bookDescription = u"Journal des visites à la cache " + self.bookTitle
            headerFile = None

        try:
            with codecs.open(headerFile, 'r', 'utf-8') as f:
                self.fXML.write(f.read())
        except:
            self.fXML.write('<title>' + bookTitle + '</title>\n')
            self.fXML.write('<description>' + bookDescription + '</description>\n')

        dates = sorted(self.days)
        for dateLog in dates:
            firstLog = True
            dayLogs = self.days[dateLog]
            dayLogs.reverse()
            for (idLog, idCache, titleCache, typeLog, natureLog, textLog, imagesList) in dayLogs:
                # logId, cacheId or tbID, title, type, nature
                # building a local cache of the HTML page of each log
                # directory: Logs and 16 sub-directories based on the first letter
                # An empty body can still have captions. Only list entries need loading.
                if textLog is None:
                    (cacheTitle, textLog, imagesList) = self.getLog(dateLog, idLog, idCache, titleCache, typeLog, natureLog)
                if keyword and not (matches(textLog) or
                                    any(matches(caption) for _, caption, _ in imagesList)):
                    continue
                if firstLog:
                    self.nDates += 1
                    self.fXML.write('<date>%s</date>\n'%self.__formatDate(dateLog))
                    firstLog = False
                self.nLogs += 1
                self.outputLog(dateLog, idLog, idCache, titleCache, typeLog, natureLog, textLog, imagesList)
        self.fXML.write('<date>Icons : Groundspeak (Copyright) | https://www.geocaching.com/about/logousage.aspx</date>\n')
        self.fXML.write('<date>Source : GarenKreiz/Geocaching-Journal @ GitHub (CC BY-NC 3.0 FR) | https://github.com/GarenKreiz/Geocaching-Journal</date>\n')
        self.fXML.close()
        print('Logs: ', self.nLogs, '/', self.allLogs, 'Days:', self.nDates, '/', len(dates))
        print('Result file:', fNameOutput)

    def __formatDate(self, date):
        """
        format date in readable form, according to local settings
        """

        strTime = date+" 00:00:01Z"
        t = 0
        try:
            t = int(time.mktime(time.strptime(strTime, "%Y/%m/%d %H:%M:%SZ")))
        except:
            pass
        date = time.strftime('%A %d %B %Y', time.localtime(t))
        date = re.sub(' 0', ' ', date).capitalize()
        return date

    def __parseDate(self, date):
        """
        parse date to YYYY/MM/DD form
        """

        if (date.find('[0-9/[0-9][0-9]/[0-9]') == -1):
            try:
                t = int(time.mktime(time.strptime(date, "%A %d %B %Y")))
                date = time.strftime('%Y/%m/%d', time.localtime(t))
            except:
                pass
        return date

    def __normalizeDate(self, date):
        """
        normalize date in YYYY/MM/DD form
        """

        date = re.sub('[-. ]+', '/', date)
        date = re.sub('/+$', '', date)
        (y, m, d) = date.split('/')
        if int(m) > 12:
            print("Date format month/day/year not supported. Choose another format in the web site preferences (day/month/year).")
        if int(d) > 1969:
            # dd.mm.yyyy
            d, y = y, d
        elif int(y) < 1970:
            # dd.mm.yy
            d, y = y, int(d)+2000
        date = '%02d/%02d/%02d'%(int(y), int(m), int(d))
        return date


if __name__ == '__main__':
    def usage():
        print('Usage: python processLogs.py [-q|--quiet] <input> logbook.xml')
        print('    or python processLogs.py [-q|--quiet] geocaching_logs.html logbook.html')
        print('')
        print('   <input>')
        print('       local dump of a geocacher\'s logs page, a cache page or a trackable page')
        print('       sauvegarde locale de la page des logs d\'un geocacher, d\'une cache ou d\'un trackable')
        print('       wwww.geocaching.com to download the logs pages')
        print('       wwww.geocaching.com pour télécharger les pages de logs')
        print('   logbook.xml')
        print('       content of all log entries with reference to pictures')
        print('       contenu de tous les logs avec reférences aux images')
        print('   logbook.html')
        print('       web page with all logs and images (using xml2print.py)')
        print('       page web avec tous les logs et images (utilise xml2print.py)')
        print('')
        print('   -q|--quiet')
        print('       less verbose console output')
        print('       exécution du programme moins verbeuse')
        print('   -s|--start startDate')
        print('       start processing log at date startDate (included, format YYYY/MM/DD)')
        print('       commence le traîtement des logs à partir de la date startDate incluse (format AAAA/MM/JJ)')
        print('   -e|--end endDate')
        print('       stop processing log after date endDate (format YYYY/MM/DD)')
        print('       arrête le traîtement des logs après la date endDate (format AAAA/MM/JJ)')
        print('   -r|--refresh')
        print('       refresh local cache of logs (to use when the log was changed or pictures were added)')
        print('       rafraîchit la version locale des journaux (à utiiser si des modifications ont été faites ou des photos ont été ajoutées')
        print('   -u|--user user/password')
        print('       authenticate to www.geocaching.com to access the log pages')
        print('       authentification sur le site geocaching pour pouvoir consulter les logs')
        print('   -x|--exclude pattern')
        print('       exclude logs whose type matches pattern, can be repeated (-x Write, -x Maintenance, -x Coords...)')
        print('       exclut les logs contenant un pattern, répétition possible (-x Write, -x Maintenance, -x Coord...)')
        print('   -i|--include pattern')
        print('       include logs whose type matches pattern, can be repeated (-i favorite...)')
        print('       inclut les logs contenant un pattern, répétition possible (-i favorite...)')
        print('   --select keyword')
        print('       keep logs containing the keyword in the text or a picture caption (case-insensitive)')
        print('       garder les logs contenant le mot-clé dans le texte ou une légende de photo, sans distinction de casse')
        print('   -a|--append logfile.xml')
        print('       append the logs to an existing logfile.xml, create a new one')
        print('   -w|--warnings')
        print('       show warnings for logs without images')
        print('   -h|--help')

        sys.exit()

    import getopt

    try:
        opts, args = getopt.getopt(sys.argv[1:], "hcrqws:e:x:i:u:a:w", ['help', 'cache', 'refresh', 'quiet', 'warnings', 'start', 'end', 'exclude', 'include', 'user', 'append', 'select='])
    except getopt.GetoptError:
        usage()

    verbose = True
    warnings = False
    startDate = None
    endDate = None
    refresh = False
    excluded = []
    included = []
    keyword = None
    user = None
    password = None
    appendFile = None


    for opt, arg in opts:
        if opt == '-h':
            usage()
        elif opt == "-q":
            verbose = False
        elif opt == "-w":
            warnings = True
        elif opt == "-r":
            refresh = True
        elif opt == "-s":
            if len(arg.split('/')) != 3:
                print("!!! Bad start date format, use YYYY/MM/DD")
                print("!!! Format de date de debut faux, utiliser AAAA/MM/JJ")
                sys.exit(1)
            startDate = arg
        elif opt == "-e":
            if len(arg.split('/')) != 3:
                print("Bad end date format, use YYYY/MM/DD")
                print("Format de date de fin faux, utiliser AAAA/MM/JJ")
                sys.exit(1)
            endDate = arg
        elif opt == "-x":
            excluded.append(arg)
        elif opt == "-i":
            included.append(arg)
        elif opt == "--select":
            keyword = arg
        elif opt == "-u":
            credentials = arg.split('/')
            if len(credentials) != 2:
                print("!!! Bad credentials: use user/password")
                print("!!! Mauvais format : utiliser utilisateur/mot_de_passe")
                sys.exit(1)
            user = credentials[0]
            password = credentials[1]
        elif opt == "-a":
            appendFile = arg

    print("Excluded:", excluded)
    print("Included:", included)

    # use ~/.georc from geo-* to store USERNAME and PASSWORD (double quoted)
    if not user and os.path.isfile(os.path.expanduser('~/.georc')):
        with codecs.open(os.path.expanduser('~/.georc'), 'r', 'utf-8') as fr:
            for l in fr.readlines():
                if l.find('USERNAME=') == 0:
                    user = re.sub('USERNAME="(.*)".*','\\1',l.strip())
                if l.find('PASSWORD=') == 0:
                    password = re.sub('PASSWORD="(.*)".*','\\1',l.strip())
    if len(args) == 2:

        xmlFile = "logbook.xml"
        if re.search(".xml", args[1], re.IGNORECASE):
            xmlFile = args[1]

        logbook = Logbook(verbose, warnings, startDate, endDate, refresh, excluded, included, user, password)

        # optional initial phase : read previous logbook to add old logs
        if appendFile:
            if os.path.isfile(appendFile):
                print("Logs from existing file %s"%appendFile)
                logbook.parseLogbook(appendFile)

        # first phase : concatenate all logs in XML format, with filtering
        if re.search(".htm[l]*", args[0], re.IGNORECASE):
            logbook.parseHTMLLogs(args[0])
        elif re.search(".xml", args[0], re.IGNORECASE):
            logbook.parseLogbook(args[0])
        elif re.search("www.geocaching.com", args[0], re.IGNORECASE):
            logbook.getAllLogs()

        logbook.generateLogbook(xmlFile, keyword)

        # second phase : from XML to generated HTML
        if re.search(".htm[l]*", args[1], re.IGNORECASE):
            import xml2print
            xml2print.xml2print(xmlFile, args[1], printing=False, groupPanoramas=True, compactGallery=True, icons=True)
        print("That's all folks!")
    else:
        usage()
