from tests.pages.login_page import LoginPage
from tests.pages.main_page import MainPage

class TestLoginFromMainPage:
    def test_guest_can_go_to_login_page(self, browser):
        link = "http://127.0.0.1:5001/"
        page = MainPage(browser, link)
        page.open()
        page.go_to_login_page()

        login_page = LoginPage(browser, browser.current_url)
        assert login_page.should_be_login_url(), "URL для входа не найден"

    def test_guest_should_see_login_link(self, browser):
        link = "http://127.0.0.1:5001/"
        page = MainPage(browser, link)
        page.open()
        assert page.should_be_login_link(), "Ссылка не найдена"