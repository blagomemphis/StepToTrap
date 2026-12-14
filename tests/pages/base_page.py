from selenium.common import NoSuchElementException
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class BasePage:
    def __init__(self, browser, url):
        self.browser = browser
        self.url = url

    def open(self):
        self.browser.get(self.url)

    def is_element_present(self, how, what):
        try:
            self.browser.find_element(how, what)
        except NoSuchElementException:
            return False
        return True

    def wait(self, condition):
        return WebDriverWait(self.browser, 10).until(condition)

    def get_alert_text(self):
        alert = self.wait(EC.alert_is_present())
        alert_text = alert.text
        alert.accept()
        return alert_text
