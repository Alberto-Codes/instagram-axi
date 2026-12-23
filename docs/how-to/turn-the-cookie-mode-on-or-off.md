# Turn the cookie mode on or off

Use this guide to let `instagram-axi` read a post that needs a login, with the login of your browser.
Only the account owner does these steps. An agent does not turn on the mode.

**Risk:** the cookie mode uses your logged-in browser session for automated requests. The terms of Instagram prohibit automated access without permission, with or without a login.
Instagram can limit, check or permanently disable an account that a third-party tool uses.
Use a secondary account. Keep your main account out of cookie mode.
No evidence shows that 20 requests in 24 hours is safe. The decision to turn on the mode is yours.

**The limits of the tool:**

- Each command tries without cookies first. The tool sends cookies only for a post that gives `this post needs a login` or `Instagram gave no data for this post without a login`, for one post data request, after a pause of 4 seconds.
- The tool never sends cookies to the embed page, to the image server or for a profile.
- A maximum of 20 requests with cookies in 24 hours.
- After a challenge, a checkpoint, a login refusal with cookies or a rate limit, the command stops, and the tool sends no cookies for 24 hours.
- The tool never reads or keeps a cookie. `yt-dlp` reads the cookies of the browser for each request with cookies.

[access-path.md](../explanation/access-path.md#cookie-mode) gives the reasons of the limits.

## Turn on the mode

1. Log in to Instagram in the browser, with the account that you accept to use.

2. Find the profile directory of the browser. For Firefox, open `about:profiles` and copy the "Root Directory" of the profile with the login.
   For the Flatpak build of Firefox, the directory is below `~/.var/app/org.mozilla.firefox/.mozilla/firefox/`.

3. Turn on the mode with the browser and the profile directory:

   ```bash
   instagram-axi setup login firefox:~/.var/app/org.mozilla.firefox/.mozilla/firefox/<name>.default-release
   ```

   ```
   cookie_mode: on
   browser: "firefox:~/.var/app/org.mozilla.firefox/.mozilla/firefox/<name>.default-release"
   setting: ~/.config/instagram-axi/config.json
   limits: "cookies only for a post that needs a login; a maximum of 20 cookie requests in 24 hours; no cookie requests for 24 hours after a challenge, a login refusal with cookies or a rate limit"
   note: the cookie mode uses the login of this browser for automated requests; Instagram can block the account
   help[2]:
     - Run `instagram-axi doctor` to see the cookie mode
     - Run `instagram-axi setup login --off` to turn off the cookie mode
   ```

   Plain `firefox` also operates when the browser has only one profile. With more than one profile, `yt-dlp` uses the profile whose cookie file changed last, so give the directory.

4. Examine the mode. `doctor` reads the setting and the record. It makes no request with cookies.

   ```bash
   instagram-axi doctor
   ```

   ```
   cookie_mode:
     state: on
     browser: "firefox:~/.var/app/org.mozilla.firefox/.mozilla/firefox/<name>.default-release"
     requests: 0 of 20 in the last 24 hours
     refusal: none
   ```

After that, the tool uses the mode by itself. A post that needs a login shows `access: login in use` in the signals of `post`.
A public post still shows `access: no login`.

The cost in requests with cookies:

| Post | Requests with cookies |
|---|---|
| A public post | 0 |
| A post that needs a login, not in the cache | 1 for the post data, and 1 for the video of `transcribe` or `frames` |
| A post that needs a login, in the cache | 0, or 1 for the video |
| A post that gives no data without a login (removed, or it needs a login) | 1 for each command. The cache keeps no error, so each command makes the request again. |

When the request with cookies also gives no post, the error is `this post does not exist or was removed`, with `access: "a cookie was sent; the cookie mode is on, and the login also gave no post"`. The post is gone also for your account. That costs no refusal time.

To use the mode for one command only, without the setting, give the flag:

```bash
instagram-axi post <post> --cookies-from-browser firefox:<profile directory>
```

## Turn off the mode

```bash
instagram-axi setup login --off
```

```
cookie_mode: off
setting: ~/.config/instagram-axi/config.json
help[1]:
  - Run `instagram-axi doctor` to see the cookie mode
```

The posts in the cache stay. Clear a post with `instagram-axi cache clear <post>`.

## When the mode stops

| Error | What to do |
|---|---|
| `Instagram asked the login of the browser for a check` | Open Instagram in the browser and complete the check. Wait until the time in the hint. |
| `the login of the selected browser gave no access to this post` | Log in again in the browser. The account can also be unable to see the post. Wait until the time in the hint. |
| `Instagram limits the requests of the login` | Do not use the login until the time in the hint. |
| `cannot read the cookies of the selected browser` | Correct the selection with `setup login`. Give the profile directory. |
| `this post needs a login` with a note `refuses cookie requests until <time>` | Wait until that time. |
| `Instagram gave no data for this post without a login` with `access: "no cookie sent; the cookie mode is on, but refused the cookie request"` | The tool did not send the deciding request. Wait until the time in the hint. |

`setup login` and `cache clear` do not end a refusal time.
The record is `~/.local/state/instagram-axi/login.json`, or below `$XDG_STATE_HOME`.
