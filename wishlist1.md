# Wishlist 1

Changes to the PRIDE prototype, collected now and built together when asked. Items 1–4 were built, tested and deployed to istage on 8 Nov 2026. Items 5–8 were tried first as a clickable prototype, then built in the real system (database, API, web MIS and Android app) on 22 Nov 2026, on the development Mac only. They go to the server when asked.

| # | Change | Added | Status |
|---|---|---|---|
| 1 | Make the WhatsApp chatbot multilingual | 6 Nov 2026 | Done, 8 Nov |
| 2 | Partner records what was actually collected, by waste type, with an optional photo | 8 Nov 2026 | Done, 8 Nov |
| 3 | Campaigns that build a different question sequence for each person | 8 Nov 2026 | Done, 8 Nov |
| 4 | Document library for admins, with draft and published documents | 8 Nov 2026 | Done, 8 Nov |
| 5 | Waste collectors get their own app: notifications, acknowledgement, OTP, navigation, live tracking, recording the waste | 20 Nov 2026 | Live on istage since 22 Nov 2026 |
| 6 | All communication on WhatsApp; no SMS anywhere | 20 Nov 2026 | Live on istage since 22 Nov 2026 |
| 7 | Four kinds of user: super admin, power user, agency (partner), waste collector | 21 Nov 2026 | Live on istage since 22 Nov 2026 |
| 8 | Activity log for the admin: who did what, when, from which app and IP address | 22 Nov 2026 | Live on istage since 22 Nov 2026 |

## 1. Make the WhatsApp chatbot multilingual

**Asked for:** the WhatsApp chatbot works in more than one language.

**What the RFP says:** text and voice in English, Hindi, Kannada and Tamil. The product brief also lists Telugu, which is still to be agreed.

**What it would cover in the prototype:**
- Every bot message, menu, button and question in the household's chosen language. The chatbot already asks for the language at the start, but today it replies only in English.
- A way to change language later from the menu.
- Confirmations, reminders, rating requests and replies to queries sent in the household's language.
- Question bank and question sets with a translation for each language, so personalised sets go out in the right language.
- The MIS showing each household's language. Team replies are written in any language, with the household's language shown beside the reply box.

**To check before building:**
- Translations: the prototype would use draft translations, to be checked by native speakers before any real use.
- Voice notes: the live service needs speech-to-text and text-to-speech (for example Bhashini). The prototype can only show where they fit.
- Telugu: include it or not.

## 2. Record what was actually collected, by waste type

**Asked for (meeting, week of 2 Nov):** what a household gives at the door often differs from what it asked for. For example, it asks for 10 kg of clothes, then also hands over plastics and glass, or gives no clothes at all. When the collector is back at the collection point, the partner records in the mobile app each type of waste actually collected and how much, with a photo if needed. The photo is optional.

**What the app does today:** "Mark collected" lists the waste types the household asked for, with a weight box for each. It has "+ Add another material" and one optional photo for the whole pickup. Leaving a box empty means none of that type.

**What it would change:**
- **Collected list:** the screen starts from the requested types but makes it clear they are only what was asked for. Each type can be marked "Not given", and any other type added.
- **Weight per type, in kg.**
- **One optional photo for the whole pickup** (no photo per type).
- **Asked vs collected:** the MIS request page and the partner app show what was asked for next to what was collected, so differences are easy to see.
- **Later entry:** recording can happen after the visit, back at the collection point. The entry can be corrected for **one week** after saving, then it locks.
- **Reports use collected amounts:** the dashboard's "collected by material" already uses the weighed amounts and stays that way.

**Decided (8 Nov):**
- Units: **kg only**.
- Photos: **one per pickup, optional**.
- Corrections: allowed for **one week** after saving.

**Still to confirm:** who can correct within that week. The plan assumes the partner, and the central team as well, with every change kept in the request's timeline.

## 3. Campaigns that build a different question sequence for each person

**Asked for:** in the web MIS, the team creates a **campaign**: gives it a name and picks the season and the festival or other event. The system then pulls matching questions from the question bank and builds each person's own sequence from their profile: **age, gender, season, festival**. Every person's campaign is different. In a Diwali campaign, for example, a 15-year-old girl, a 45-year-old woman and a 40-year-old man each get substantially different questions. The team can see every campaign planned for each person, with the questions in order.

**What exists today:** the Questionnaires page has a "Personalised" tab that builds a short set for each household from its age and gender plus *today's* season and festival, and sends it straight away. There is no named campaign, no choice of season or event, no plan to look at beforehand, and only up to five questions per person.

**What it would add:**
- **Campaigns page in the MIS.** Create a campaign with a name, a season, a festival or other event (picked from the calendar, or a new one created on the spot), start and end dates, how many questions per person, and the gap between messages.
- **Building each person's plan.** For every household who has agreed to questions, the system picks questions tagged for the campaign's season and event that suit the person's age band and gender, and orders them. Questions specific to the person and the event come first, broader ones later, and nothing they were asked before is repeated. Two people with different profiles get different sequences, and the plan shows why each question was chosen.
- **Review before sending.** See the campaign by person, with their profile and numbered questions, or by question, with how many people get each one. Remove or swap a question for one person, or exclude a person, before launch.
- **Sending in sequence.** Questions go out one message at a time on WhatsApp, spaced by the gap. A person's next question can depend on their earlier answer, as follow-up questions already do.
- **Per-person view.** On a household's page: every campaign planned for them, with the question sequence and what they have answered so far.
- **Results.** For each campaign: who has answered and how far each person got, with the answers split by gender and age band, as on the Responses tab.
- **Question bank sections.** Questions grouped by theme (clothes, festivals, paper and metal, reuse, rewards), so a campaign draws from the right sections for the event as well as matching the profile.

**To check before building:**
- **Under-18s.** The example includes a 15-year-old. Today's age bands start at 18–25. India's data protection law (DPDP) needs verifiable parental consent before processing a child's data, so asking minors questions needs a decision: add an "Under 18" band with parental consent, or keep campaigns to adults only.
- **Age bands:** keep the current bands (18–25, 26–40, 41–60, 60+) or use finer ones?
- **Pace:** how many questions per campaign, and how often (one a day, one a week)?
- **Overlap:** can one person be in two campaigns at once, or do campaigns queue?
- **Who approves a campaign** before it is sent?
- **Relation to today's Personalised tab:** replace it with campaigns, or keep it for quick one-off sends.

## 4. Document library for admins, with draft and published documents

**Asked for:** a document management system in the web MIS, for the admin role only. An admin uploads content (Word files, PDFs, images and other files) with a **title**, a **description** and the **attachment**. Each document is either a **draft** or **published**. Drafts are kept but never used further. Published documents will later feed the AI knowledge base (a vector database that the chatbot's answers draw on); that step comes later. Saving the documents safely matters most now.

**What it would add:**
- **Documents page in the MIS**, visible to admins only.
  - A list showing title, description, file type and size, status (Draft or Published), who uploaded it and when. Search, plus filters for status and file type.
  - **Upload:** title (required), description, and **one file**: Word, PDF, images, Excel, PowerPoint, plain text and similar. **No video or audio.** Size limit 25 MB.
  - **Draft or published:** chosen on upload and changeable later with Publish and Move to draft. New uploads start as drafts.
  - **Open or download** the file. PDFs and images preview in the browser.
  - **Edit** the title and description, **replace the file** (previous versions are kept), or **delete** the document after a confirmation step. Deleting is a **soft delete**: the document is hidden from the list and from the AI step, but kept and can be restored from a "Deleted" view.
- **Stored safely:** files sit on the server outside the public web folder and can only be reached by a signed-in admin. Each file gets a checksum, so damaged or duplicate uploads can be spotted.
- **Ready for the AI step:** each document records whether it is published and when it last changed, so the later knowledge-base step can pick up only published documents and re-read them when they change. Drafts are never included.
- **History:** who uploaded, edited, published, moved to draft or deleted each document, and when.

**Decided (8 Nov):**
- **No video or audio** files. Size limit 25 MB.
- **One file** per document.
- **No categories.**
- **Soft delete:** deleted documents are hidden but recoverable.

## 5. Waste collectors get their own app

**Asked for (20 Nov 2026), a change of scope:** the person who collects the waste from the home has a smartphone, so the collector gets the mobile app too. Until now, collectors were assumed to have a basic phone and received pickups by SMS.

1. **Two kinds of sign-in in the same app:** partner (as today) and waste collector.
2. **Notification:** when the partner assigns a pickup, the collector gets a notification in the app with the details: where to collect from and what.
3. **Acknowledge:** the collector taps a button that says, in effect, "I'll go to this place and collect the waste".
4. **WhatsApp to the household on acknowledgement:** "Mr XYZ will come to collect your waste at this time. Your OTP is NNNN. Please give it to him when he arrives."
5. **Live tracking:** once the collector starts the journey, the admin sees on a map who is travelling where, while the app is on.
6. **Navigation:** the app guides the collector by road to the address the request was raised from.
7. **OTP at the door:** the collector asks the household for the OTP and enters it. The pickup details open only after a correct OTP.
8. **Record what was collected:** the household may have asked only for clothes but also hands over plastic or glass, or gives less. The collector can add types, remove them and enter what was actually collected, then submits.
9. **Dashboard notified:** the MIS shows that this collector went to this place and collected this, in the right places, so the admin can see who is doing what at any time.
10. **Standard account features:** change photo, change password, and the other things any app has.
11. **Dashboard:** this leads to many changes in the MIS. Work out what they are and make them (the suggested list is below).

### What it would change

**A. Collector side of the app (new)**
- **Sign-in** as a collector. Their account is created when the partner adds them, as today, and linked to their collector record.
- **Home:** new assignments (with an unread badge), today's and upcoming pickups, and their own history and ratings.
- **Notification** when a pickup is assigned, reassigned or cancelled. Tapping it opens the pickup.
- **Pickup details:**
  - household's first name, area and time slot
  - waste types asked for and the estimated kg
  - the partner's note
  - the full address, shown once the collector has acknowledged
- **"I'll collect this" button.** It also sends the household's WhatsApp message with the OTP.
- **"Start journey"** begins navigation and live location sharing. **"I've arrived"** stops navigation.
- **Navigation** to the address. The simplest option opens Google Maps' turn-by-turn directions; an in-app map is the alternative (see questions).
- **OTP entry,** with a limited number of tries, then the **collection form:**
  - each type asked for, which can be marked "Not given"
  - any other type can be added
  - kg for each type and an optional photo
  - this is the same form the partner uses today (wishlist item 2)
- **Submit:** the request is marked collected, the household is asked to rate the visit (as today), and the partner and the MIS see it at once.
- **Account:** profile photo, change password, language, sign out, help, and the TSS helpline.

**B. Partner side of the app (changes)**
- Each pickup shows the collector's progress: **Assigned → Acknowledged → On the way → Arrived → Collected**.
- An alert when a collector has not acknowledged within a set time, so the partner can call them or reassign.
- Partners manage their collectors' app accounts: create the sign-in, reset the password, switch it off. This is the existing switch-off, now also covering sign-in.
- Recording the waste moves to the collector at the door. The partner can still correct it within a week, as wishlist item 2 allows.

**C. WhatsApp to the household**
- On acknowledgement: collector's name (and photo, if agreed), time slot and the OTP.
- Suggested: an "on the way" message when the journey starts.
- A "send my OTP again" option in the WhatsApp menu.
- The thank-you and rating request after collection stay as they are.

**D. Central MIS (dashboard)**
- **Live map:** collectors on a trip now, with their position, the route so far and the destination; the request and the time each was last seen; filters by zone and partner.
- **"Who is doing what now" board:** every open pickup with its current step and how long it has been in that step.
- **Request timeline** gains these steps, each with its time and GPS point:
  - notified, acknowledged, journey started, arrived
  - OTP checked (including failed tries), collected
- **New alerts:**
  - not acknowledged in time
  - several wrong OTPs
  - no movement for a long time while on the way
  - collected far from the household's location
- **Collector pages:** app account and last seen; trips, distance and time on the way; on-time arrivals; acknowledgement time.
- **Reports:**
  - time from assignment to acknowledgement, and travel time
  - on-time arrival rate and OTP success rate
  - collected amounts recorded at the door
- **Users and roles:** collectors become app users with the role "collector". The central team can sign them out remotely, as they can partners today.
- The **collector SMS simulator** page goes. Collectors are reached in the app and on WhatsApp (item 6), and the MIS shows a log of those messages instead.

**E. Server and data**
- **Collector sign-in:** a user account linked to the collector record, with sessions per device (JWT, as for partners).
- **Push notifications:** device tokens per sign-in, through Firebase Cloud Messaging.
- **Pickup OTP:** stored hashed, with an expiry, a count of tries and the time it was used.
- **Trips:** start, arrival, end, and location points (latitude, longitude, time, accuracy).
- **Request steps** as listed under D.
- **New endpoints** for the collector app, trips and the live map. The ERD, API catalogue and data model doc need updating.

**F. Privacy and safety (suggested)**
- Location is tracked **only during an active trip**, from "Start journey" to submission, never all day.
- The collector agrees to this once in the app.
- Location trails are deleted after a set period.
- The household's full address and phone number are visible only after the collector acknowledges, and only until the pickup is done.

### To check before building
1. **Collector sign-in:** user name and password like partners, or mobile number with a one-time code sent on WhatsApp (no SMS, item 6)?
2. **Recording the waste:** collector at the door only, or can the partner still record it as well (and correct within a week)?
3. **Declining:** can a collector say "I can't go"? How long can a pickup go unacknowledged before the partner is alerted?
4. **Fallback when the app isn't acknowledged:** *Decided 20 Nov: no SMS* (item 6). The fallback is a WhatsApp message to the collector, then an alert to the partner.
5. **Maps:** *Assessed 22 Nov: feasible with no paid service. Built and tested on the local machine the same day (see "Built locally" below); not on the server yet.* The approach:
   - **Road routes:** our own routing engine (Valhalla, open source) on our server, with the Karnataka OpenStreetMap extract. It has a scooter mode, turn-by-turn sentences and trail snapping.
   - **Map display:** our own Bengaluru map file (about 39 MB) shown with MapLibre, on the web and in the app.
   - **Collector guidance:** hand off to the Google Maps app in two-wheeler mode (free, no key), plus the route line in our app.
   - **Household location:** ask for a WhatsApp location pin; typed addresses can't be located reliably.
   - **Limits:** no live traffic, many small lanes have no name on the map, and no Kannada voice instructions.
   - The public free servers the prototype uses today are for demos only: one request a second, no uptime guarantee.
6. **Tracking:** only during a trip? How often (for example every 15–30 seconds)? How long are trails kept?
7. **OTP:**
   - 4 or 6 digits? Valid until when?
   - What if the household lost it or isn't home: resend by WhatsApp, or the partner confirms instead?
8. **Collector's photo** in the household's WhatsApp message: yes or no?
9. **Calling:** does the collector see the household's number, or is the call masked through the platform?
10. **Weak network:** let the collector submit offline and send it later?
11. **Prototype limits:** real push notifications need a Firebase project. Real navigation and tracking can be shown on a phone or the emulator with a simulated route.

## 6. All communication on WhatsApp; no SMS anywhere

**Decided (20 Nov 2026):** every message the platform sends goes on **WhatsApp**. Nothing is sent by SMS. Everyone the platform talks to is expected to have a WhatsApp number: households, waste collectors and partner coordinators.

**What it would change**
- **Collectors:** the SMS with pickup details goes. Collectors get the app notification (item 5) and a WhatsApp message with the same details, which is also the fallback if the app notification is missed.
- **Partner app:**
  - The Assign screen says "The collector gets a notification and a WhatsApp message", not "SMS".
  - The note field's help says it goes in the collector's message.
  - The toast reads "Assigned to … WhatsApp sent".
  - The collector profile shows "WhatsApp number", not "Mobile (SMS only)".
  - Add/Edit collector drops the line "Collectors use a basic phone. They get pickup details by SMS".
- **Partner coordinators:**
  - New-request alerts and other messages to partners go on WhatsApp (and in the app).
  - Any sign-in or password-reset code goes on WhatsApp too.
- **Central MIS:**
  - The **Collector SMS simulator** page (/sms) is removed.
  - "Messages sent" on a request lists WhatsApp and in-app messages only.
  - Phone fields for collectors and partners are labelled "WhatsApp number" and checked as such.
  - The Demo page and help text stop mentioning SMS.
- **Server and data:**
  - The SMS channel is retired: notifications are WhatsApp or in-app.
  - The collector's pickup message (today built as an SMS) becomes a WhatsApp message template.
  - The Collector model's note "Has a basic phone: SMS only" is replaced.
  - Existing SMS records in the sample data are relabelled or reseeded.
- **WhatsApp Business rules:** messages that the platform starts (assignments, OTPs, reminders) must use **pre-approved templates** on the WhatsApp Business API, and each person must have agreed to receive them. Collectors and partners agree when their account is created; households already agree in the chatbot.
- **Other material to update when built:**
  - the clickable HTML app prototype and the walkthrough video (both mention SMS)
  - the ERD, API catalogue, deck and data model doc wherever they say SMS

**To check before building**
1. Is a **separate WhatsApp number** needed for collectors and partners, or is everything sent from the same business number as the households' chatbot?
2. If a person's number turns out not to be on WhatsApp, should the MIS simply flag it for the team to follow up?

## 7. Four kinds of user

**Asked for (21 Nov 2026):** the users are now clear.

| User | Where they sign in | Who | What they can do |
|---|---|---|---|
| **Super admin** | Web | The system administrator | Everything, including the full configuration: **user management, role management and master management**. Signs in as the admin. |
| **Power user** | Web | The **BBC Media Action** team, including the central PMU and coordination team | Sees everything and does all the operational work: dashboard and data visualisations, sending requests to agencies, the **question module** (question bank, campaigns), the responses and analytics. **No** user management, role management or master management. |
| **Agency (partner)** | Mobile app | The agencies that process the orders the central team sends them | See the pickups sent to them and assign each one to one of their waste collectors (as in today's partner app). |
| **Waste collector** | Mobile app | The person who collects from the home | The collector app in item 5: notification, acknowledge, OTP, navigation, tracking, recording what was collected. |

**First step asked for:** a clickable prototype with a demo user name for each kind of user, connected so one request can be followed through every role. The real system is changed only after testing, when asked.

**To check when testing:**
- **Documents library:** today it is for the admin only. Should power users also manage it? In the prototype the super admin can switch it on for power users on the Roles page.
- **Who sends requests to agencies:** the prototype lets power users do it (they "do all the operational work"), and the super admin too.
- **Who manages an agency's collectors:** the prototype lets the agency add and switch off its own collectors, and the super admin manage all users.

## 8. Activity log

**Asked for (22 Nov 2026):** an **activity log**, open to the **super admin only**, so the team can see who is doing what.

- **Every activity is logged**, for example:
  - signing in to the web MIS or the mobile app
  - an alert or message sent by the MIS to any user
  - an assignment
  - every other action
- **Each entry shows:**
  - date and time
  - user name
  - **IP address**
  - the action taken
- **Filters at the top:**
  - **From** and **To** date and time
  - optionally **a user**, to list everything that user did in that period

**What it would cover:**
- **Who:** every signed-in user, households (actions on WhatsApp) and the platform itself (messages, notifications and alerts it sends).
- **Where:**
  - web MIS, mobile app, WhatsApp or platform
  - the IP address. The live system records it at the server for every request; behind Apache that means the X-Forwarded-For header.
  - in a real build, also the device and browser (user agent)
- **What:**
  - **Account:** sign-in, failed sign-in (with the user name tried), sign-out
  - **Pickup work:**
    - request created
    - sent to an agency, denied, assigned or reassigned
    - acknowledged, declined
    - journey started, arrived
    - OTP checked, wrong OTP, OTP locked, new OTP sent
    - collected, weights corrected, cancelled, rated
  - **Communication:** every WhatsApp message and app notification sent, alerts raised and marked done
  - **Admin changes:** users, roles and permissions, masters, settings, documents, questions and campaigns
  - **Mobile app account actions:** collectors added by agencies, profile and password changes
- **Page:**
  - the filters: From/To, user, app, kind of action, and a text search
  - quick ranges: last 24 hours, 7 days, 30 days
  - a count of activities in the period, by kind
  - each entry links to its request
  - export to CSV
- **Safety:**
  - entries can't be edited or deleted from the MIS
  - passwords and OTPs are never written to the log
  - entries are kept for an agreed period

**To check before the real build:**
1. How long should activity entries be kept: 1 year, or the whole project?
2. Should power users see the activity of their own team, or should it stay strictly super admin?
3. Should exports from the activity log themselves be logged? The prototype does log them.

## Built locally on 22 Nov 2026: our own road routing and Bengaluru map

Built and tested on the development Mac only. It goes to the server when asked.

- **Routing service** (`prototype/routing`): the open-source Valhalla engine on Karnataka OpenStreetMap data. It gives shortest road routes with turn-by-turn steps in English or Hindi, by two-wheeler, on foot, by car or by bicycle. It also gives road distances between many points and snaps GPS trails to roads. No outside or paid service is used.
- **Our own Bengaluru map file** (37 MB), cut from the free Protomaps world map.
- **PRIDE API:** passes `/api/routing/*` through to the routing service. Partners, collectors, households and requests now have a map position (latitude and longitude). Existing records were given sample positions near their zone centre, until real ones come from WhatsApp location pins.
- **Prototype v3:**
  - Journeys use our own routes and map.
  - The agency sees its collectors nearest by road first; the central team sees agencies the same way.
  - Each request page shows the planned route.
  - Settings shows the routing server's status.
- **Android app 2.3.0:**
  - The collector list shows road distance and time, nearest first.
  - A new Road Route screen shows the route on the map, the steps, two-wheeler or on-foot, from the collector's base or from the phone's location, and "Open in Google Maps".
  - The Bengaluru map is saved to the phone once after sign-in and then works without a network.

**For the server later:** the routing service needs Python 3.12 or newer (istage has 3.13), about 3 GB of memory for the one-time build, and about 0.5 GB of disk.

## Built locally on 22 Nov 2026: items 5 to 8 in the real system

Asked for on 22 Nov: "make it dynamic": endpoints, database changes, the web MIS and the Flutter app, on the local machine first. Built and tested on the development Mac only.

**Decided before building (22 Nov):**
- **Notifications:** in the app for now. The app asks the server every few seconds and shows a normal Android notification with sound. Real push (Firebase) can be added later without changing the screens.
- **Collector sign-in:** user name and password, as in the clickable prototype. The agency creates it and can reset the password.
- **Live location:** only during a trip, every 15 seconds, while the app is open.
- **Sample data:** kept. The upgrade adds to it and can run on the server the same way.

**Database (the upgrade keeps existing data):**
- New tables: `trip`, `trip_point`, `activity`, `role_permission`, `app_setting`.
- New columns:
  - `pickup_request`: the collector's stage and its times, the OTP (hash only, tries, lock), where the collection was recorded, who recorded it
  - `app_user`: the collector it belongs to, profile photo, last seen
  - `notification`: the user, a title, when it was read
- Roles are now `superadmin`, `power`, `partner`, `collector`. The account `admin` became the super admin.
- Every collector got an app sign-in (first name, password 123456). Power users `meera` and `arjun` were added (password power123).
- Old collector SMS records are relabelled as WhatsApp. The SMS simulator and its endpoints are gone.

**API (new or changed):**
- `/api/collector/*`: summary, pickups, acknowledge, decline, start, location, arrived, OTP check, collected, photo.
- `/api/me/notifications` and `/api/me/photo`.
- `/api/live`: collectors on a trip, and every open pickup with its step.
- `/api/roles`, `/api/settings`, `/api/activity`, `/api/activity.csv`.
- `/api/requests/{id}/otp` and `/api/partner/requests/{id}/otp`: send the household a new OTP.
- Sign-in checks the app: web roles only on the MIS, agencies and collectors only on the mobile app.
- Every MIS endpoint checks the user's permission for its module.
- The older agency endpoints still work, so app 2.3 keeps working for agencies.

**How a pickup moves now:** new, with the agency, assigned (waiting for the collector), acknowledged, on the way, at the door, collected, rated.
- The household gets the collector's name and a 4-digit OTP on WhatsApp when the collector acknowledges, not when the agency assigns.
- The OTP is shown only to the household. The MIS, the logs and the agency never see it.
- 5 wrong tries lock it. A new OTP comes from the central team, the agency, or the household typing OTP on WhatsApp.

**Web MIS:**
- **Live map** (our own Bengaluru map): position, trail, planned route and household for each trip, plus a board of every open pickup and how long it has been at its step.
- **Request page:** the collector's progress, OTP status, "Send a new OTP", and the trip on a map.
- **Activity log** (super admin only): From and To, user, app, kind of action, search, quick ranges, counts, CSV export.
- **Settings:** users for all four roles, roles and permissions for the power user, OTP and tracking settings.
- **Menu:** follows the user's permissions.
- **Alerts:** not acknowledged in time, wrong OTPs, no movement on the way, collection recorded far from the household.

**Android app 3.0.0 (one app, two sign-ins):**
- **Collector:**
  - home with new and current pickups, and a phone notification for each new pickup
  - "I'll collect this" or "I can't go"
  - route on the saved Bengaluru map, by two-wheeler or on foot; "Start journey" shares the position; Google Maps hand-off; "I've arrived"
  - OTP entry, then the collection form with an optional photo
  - history and ratings, profile photo, change password
- **Agency:**
  - each pickup shows the collector's progress
  - notifications bell
  - "Send the household a new OTP"
  - a collector's app user name and password are set when adding them, and can be reset
  - recording the waste is still possible when a collector's phone isn't working (logged as recorded without the OTP)
- **Practice run:** a phone outside Bengaluru starts the route from the collector's base and moves along it, so testers elsewhere can see the live map working.

**Tested (22 Nov, local):**
- 42 checks in `backend/tests/collector_flow_test.py` and 74 in `endpoints_test.py` pass.
- `flow_test.py` passes up to its Diwali question set, which has stopped matching because Diwali ended on 12 Nov. That part is about dates, not about this change.
- One pickup was taken through the Android emulator from notification to collection, with the MIS live map, request page and activity log checked alongside.

**Not done, or to decide:**
- Real WhatsApp messages (still the simulator) and real push notifications (needs a Firebase project).
- Location in the background, with the screen off or while Google Maps is in front.
- Submitting a collection without a network and sending it later.
- Household positions are still sample values, so the "collected far from the household" alert will fire for real phones away from those points.
- The activity log is kept for ever for now; the retention period is still to be agreed.
- **Pushed to istage on 22 Nov 2026** (evening), when asked: the backend, the database upgrade on `pride_v2`, the web MIS and app 3.0.0.
  - Web MIS: https://istage.indevconsultancy.com/bbc-ma/pride/ · household's WhatsApp: `/whatsapp` · app: `/downloads/PRIDE-App-v3.0.apk` (the older link `PRIDE-Partner-App-v2.2.apk` gives the same file).
  - The upgrade made `admin` the super admin, added power users `meera` and `arjun`, gave all 13 collectors a sign-in, and relabelled 156 old SMS records as WhatsApp.
  - Backups from before the push are on istage in `~/backups/` (database, code, web folder; dated 2026-11-22).
  - Checked on the live server: the 42 collector-flow checks pass; on the emulator the istage app received a new pickup, acknowledged it and drew the road route; the MIS live map, request page and activity log open without errors.
  - Sample pickup REQ-4561 was left acknowledged by Shravan Kumar for the testers to continue.
  - The original prototype (`/bbc-ma/prototype/`, port 8010) was not touched and still answers.
- **Later the same evening, also on istage:**
  - The MIS menu was regrouped to stop the sideways scroll bar: Dashboard, Operations (Requests, Live map, Queries), Directory (Households, Agencies), Engagement (Questionnaires, Campaigns, Documents), Reports; an Alerts bell and an account menu (My account, Settings, Activity log, Sign out) on the right.
  - A fault from the first push was fixed. On istage's MariaDB 11.8, two requests arriving together from the same signed-in user could clash while updating that user's "last seen" time, and one failed with a server error (MariaDB error 1020). The API now uses the READ COMMITTED level on MySQL and MariaDB, and writes "last seen" in one guarded statement. Local MySQL never showed this fault.

**To try it locally:**
- Web MIS: http://127.0.0.1:8001 (super admin `admin` / `admin123`; power user `meera` / `power123`).
- Household's WhatsApp, where the OTP shows: http://127.0.0.1:8001/whatsapp
- Android emulator: `PRIDE-App-v3.0-local.apk` (agency `naresh` / `123456`; collector `shravan` / `123456`).
- More sample pickups: `python tests/book_pickups.py http://127.0.0.1:8001 3 --send` in `prototype/backend`.
