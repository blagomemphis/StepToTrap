import pytest
from selenium import webdriver
from tests.pages.login_page import LoginPage
from tests.pages.profile_page import ProfilePage
from selenium.webdriver.support import expected_conditions as EC
from tests.pages.register_page import RegisterPage

@pytest.fixture(scope="function")
def browser():
    options = webdriver.ChromeOptions()
    prefs = {
        "profile.password_manager_leak_detection": False,
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False
    }
    options.add_experimental_option("prefs", prefs)
    browser = webdriver.Chrome(options=options)
    yield browser
    browser.quit()

@pytest.fixture(scope="function")
def register_page(browser):
    link = "http://127.0.0.1:5001/register"
    page = RegisterPage(browser, link)
    page.open()
    return page


@pytest.fixture(scope="function")
def authorized_user(browser):
    link = "http://127.0.0.1:5001/login"

    page = LoginPage(browser, link)
    page.open()
    page.login_data("client@gmail.com", "password123")

    profile_page = ProfilePage(browser, link)
    profile_page.wait(EC.url_contains("/profile"))

    return profile_page