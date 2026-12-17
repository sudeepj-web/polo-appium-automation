"""Test accounts used by the suite."""

# Sender: used by every test except the receiver check.
MOBILE_NUMBER = "1111113347"

# User saved in the inbox's Favourites section for the account above.
# This is the receiver's account (RECEIVER_MOBILE_NUMBER below).
FAVOURITE_USER_NAME = "King of ypolo"

# Receiver: the chat tests send messages and calls to this account, and the
# receiver test logs in here to check they arrived.
RECEIVER_MOBILE_NUMBER = "1111111111"

# How the sender (MOBILE_NUMBER) appears in the receiver's inbox.
SENDER_NAME_FOR_RECEIVER = "TestSDKx"

# Names shown on each account's "My Profile" page. The suite reads this name
# to tell which account the app is logged in as, so it can reuse a login
# instead of asking for a new OTP. If a run prints "logging in again" when
# the right account was already logged in, update these to match the screen.
SENDER_PROFILE_NAME = "TestSDK7"  # the receiver's inbox shows this account as SENDER_NAME_FOR_RECEIVER
RECEIVER_PROFILE_NAME = FAVOURITE_USER_NAME

# Test OTP accepted by the backend for both test numbers above.
TEST_OTP = "1234"

# Same length as TEST_OTP, every digit different, so it can't be accepted.
WRONG_OTP = "".join(str((int(digit) + 5) % 10) for digit in TEST_OTP)
