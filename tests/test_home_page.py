"""Home page tests: travel location, filters, feed scroll and feed cards.

All tests reuse the sender's existing login (see conftest.py) and restart
the app before each test, so each one starts on the home page.

Two things on the home page are saved on the account and survive restarts:
the travel city and the filters. So every test that changes them puts them
back afterwards (home city Bengaluru, filters reset).
"""
import pytest

from pages.home_page import HomePage
from utils.device import app_is_visible_in_launcher

pytestmark = pytest.mark.home

HOME_CITY = "Bengaluru"
OTHER_CITY = "Hyderabad"


@pytest.fixture
def home(chat_home):
    """The home page, logged in as the sender, with the feed loaded."""
    page = HomePage(chat_home)
    page.wait_loaded()
    return page


# ---------- Travel: change location ----------

# TEST CASE HOME-01: Change travel location to Hyderabad; feed reloads
def test_travel_to_hyderabad(home):
    """Change location to Hyderabad.

    Checks:
    - "Change" on the location bar opens the change-location screen.
    - Typing "Hyderabad" lists "Hyderabad, Telangana"; picking it turns the
      button into "Show Hyderabad profiles".
    - After tapping it, the top of the home page reads
      "Showing people in Hyderabad".
    - The feed reloads with Hyderabad profiles (different cards than before).
    Afterwards the location is set back to Bengaluru.
    """
    try:
        # Start from the home city and note its feed
        home.ensure_home_city(HOME_CITY)
        home_feed = home.wait_for_feed()

        # Change location -> Hyderabad -> Show Hyderabad profiles
        home.choose_city(OTHER_CITY)

        # Top text and a newly loaded feed
        home.wait_for_location(home.OTHER_CITY_LABEL, OTHER_CITY)
        new_feed = home.wait_for_feed(different_from=home_feed)
        print(f"\nHyderabad feed: {new_feed}")
    finally:
        home.ensure_home_city(HOME_CITY)


# TEST CASE HOME-02: Change travel location back to Bengaluru; feed reloads
def test_travel_back_to_bengaluru(home):
    """Go from Hyderabad back to Bengaluru.

    Checks:
    - With Hyderabad showing, "Change" opens the change-location screen,
      which offers "Show Bengaluru profiles".
    - After tapping it, the top of the home page reads
      "Your Current Location Bengaluru".
    - The feed reloads with Bengaluru profiles (different cards than Hyderabad).
    """
    try:
        # Setup: be in Hyderabad first
        if home.location_city() != OTHER_CITY:
            home.choose_city(OTHER_CITY)
            home.wait_for_location(home.OTHER_CITY_LABEL, OTHER_CITY)
        other_feed = home.wait_for_feed()

        # Change location -> Show Bengaluru profiles
        city = home.show_home_city()
        assert city == HOME_CITY, f'Button offered "{city}" instead of {HOME_CITY}'

        # Top text and a newly loaded feed
        home.wait_for_location(home.HOME_CITY_LABEL, HOME_CITY)
        new_feed = home.wait_for_feed(different_from=other_feed)
        print(f"\nBengaluru feed: {new_feed}")
    finally:
        home.ensure_home_city(HOME_CITY)


# ---------- Filters ----------

# TEST CASE HOME-03: Each home filter's options can be chosen and are saved (per filter)
@pytest.mark.parametrize("filter_name", ["distance", "age", "online", "have_place", "position"])
def test_home_filter_options_are_clickable_and_saved(home, filter_name):
    """Use one home filter and check each choice is saved. Runs once per filter.

    A saved filter shows its value on the chip in orange (e.g. "Age 35-80").
    The filter is reset before and after, so the test starts and ends clean.
    Checks, per filter:
    - Distance: drag the slider to ~12 km, Save -> chip shows ~12 km;
                drag to ~3 km, Save -> chip shows ~3 km.
    - Age:      drag the lower thumb to ~35, Save -> chip shows "35-80" (about).
    - Online:   tap Yes -> chip shows "Yes"; tap No -> chip shows "No".
    - Have Place: tap Yes -> chip shows "Yes"; tap No -> chip shows "No".
    - Position: on the home page all five positions are selected by default,
                and tapping one switches it on/off. Tap Top -> chip drops Top;
                tap Bottom -> chip drops Bottom too; tap Top -> Top is back.
    """
    flt = {
        "distance": home.DISTANCE, "age": home.AGE, "online": home.ONLINE,
        "have_place": home.HAVE_PLACE, "position": home.POSITION,
    }[filter_name]

    # Start clean
    home.reset_filter(flt)
    home.wait_for_filter_reset(flt)

    try:
        if filter_name == "distance":
            for target_km, low, high in ((12, 10, 14), (3, 2, 4)):
                home.set_distance(target_km)
                value = home.wait_for_chip_value(home.DISTANCE)
                km = home._parse_km(value)
                assert low <= km <= high, f"Distance chip shows {value}, expected about {target_km} km"

        elif filter_name == "age":
            home.set_min_age(35)
            value = home.wait_for_chip_value(home.AGE)
            low, high = (int(x) for x in value.split("-"))
            assert 32 <= low <= 38 and high == 80, f"Age chip shows {value}, expected about 35-80"

        elif filter_name == "online":
            for option in home.ONLINE_OPTIONS:
                home.pick_online(option)
                home.wait_for_chip_value(home.ONLINE, option)

        elif filter_name == "have_place":
            for option in home.HAVE_PLACE_OPTIONS:
                home.pick_have_place(option)
                home.wait_for_chip_value(home.HAVE_PLACE, option)

        elif filter_name == "position":
            expected = set(home.POSITION_OPTIONS)  # home default: all five
            for option in ("Top", "Bottom", "Top"):
                home.pick_position(option)
                expected ^= {option}  # tapping switches it on/off
                home.wait_for_position_values(expected)
    finally:
        # Leave the filter clean for other tests and for the account
        home.reset_filter(flt)
        home.wait_for_filter_reset(flt)


# TEST CASE HOME-04: Apply all five home filters, then reset each to default
def test_home_reset_filters(home):
    """Apply all five home filters, then reset each one.

    Checks:
    - After applying Distance, Age, Online, Have Place and changing Position,
      every chip shows the new value.
    - Tapping Reset in each filter puts it back to its default: Distance, Age,
      Online and Have Place chips go back to just their name, and Position
      goes back to all five positions.
    """
    # Apply all five filters
    home.set_distance(12)
    home.set_min_age(35)
    home.pick_online("Yes")
    home.pick_have_place("Yes")
    home.pick_position("Top")  # switches Top off (home default is all five)
    for flt in (home.DISTANCE, home.AGE, home.ONLINE, home.HAVE_PLACE):
        home.wait_for_chip_value(flt)
    home.wait_for_position_values(set(home.POSITION_OPTIONS) - {"Top"})

    # Reset each one and check it went back to its default
    for flt in home.ALL_FILTERS:
        home.reset_filter(flt)
        home.wait_for_filter_reset(flt)


# ---------- Feed ----------

# TEST CASE HOME-05: Scroll the home feed down and back up
def test_home_feed_scroll(home):
    """Scroll the home feed down and back up.

    Checks:
    - Scrolling down shows different profile cards than at the top.
    - Scrolling back up returns to the same first cards, with the location
      bar visible again.
    """
    at_top = home.wait_for_feed()

    # Scroll down -> other cards
    home.scroll_feed("down")
    after_down = home.feed_names()
    assert after_down and after_down != at_top, "Feed did not scroll down to new cards"

    # Scroll back to the top -> same first cards
    home.scroll_feed_to_top()
    back_at_top = home.wait_for_feed()
    assert back_at_top[:2] == at_top[:2], (
        f"Top of feed changed after scrolling back: {at_top[:2]} -> {back_at_top[:2]}"
    )
    assert home.is_visible_within(home.LOCATION_BAR, 5), "Location bar not visible at the top"


# TEST CASE HOME-06: Tapping a feed card opens that person's profile
def test_feed_card_opens_profile(home):
    """Tap the first card on the home feed.

    Checks:
    - The card can be tapped and opens that person's profile page.
    - The profile shows the same name as the card, and has a Message button.
    """
    name = home.open_first_card()

    shown = home.profile_name()
    assert shown == name, f'Tapped "{name}" but profile shows "{shown}"'
    assert home.is_profile_open(), "Profile page (with Message button) did not open"


# ---------- Three-dot menu ----------

# TEST CASE HOME-07: Home menu -> Hide App -> No: app stays visible
def test_home_menu_hide_app_cancel(home):
    """Hide App from the home page's three-dot menu (cancelled).

    Checks:
    - The three dots (top right) open a menu with Hide App.
    - Hide App asks "Do you want to hide polo app?" with Yes / No.
    - Tapping No closes the question, the home page is still showing, and
      the Polo icon is still in the phone's launcher. (Yes is never tapped:
      hiding the app removes the icon the tests start the app with.)
    """
    question = home.open_hide_app_question()
    print(f"\nHide question: {question}")
    assert question, "Hide app question not shown"
    assert home.is_present(home.HIDE_APP_YES), "Yes button missing"

    home.answer_hide_app_no()
    assert home.is_visible_within(home.LOCATION_BAR, 5), "Home page not showing after No"
    assert app_is_visible_in_launcher(), "Polo icon is missing from the launcher"
