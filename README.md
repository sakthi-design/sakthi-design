# Anna University Result Portal Automation

A simple Python script to handle **heavy-traffic retries** for the Anna University result portal.

## What it does
- Repeatedly checks the result portal until it responds normally.
- Uses exponential backoff + jitter to avoid aggressive retry spam.
- Detects common overload pages/messages.
- Can send optional POST form data using `--payload-json`.
- Saves the successful HTML response locally.

## Run
```bash
python3 anna_university_result_automation.py \
  --url "https://aucoe.annauniv.edu/result/" \
  --max-attempts 30 \
  --save-html "out/result_page.html"
```

## With POST payload (optional)
```bash
python3 anna_university_result_automation.py \
  --method POST \
  --payload-json '{"register_no":"1234567890","dob":"2002-01-01"}'
```

## Notes
- If the portal uses captcha/OTP, complete those steps manually in browser.
- This script is for availability automation (traffic handling), not captcha bypass.
