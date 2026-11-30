#!/usr/bin/env python3
"""
Horror Story Bot (Hindi + Bengali)
----------------------------------
Every run makes ONE brand-new, original horror story video and posts it to a
Facebook Page (and YouTube, if YouTube secrets are set):

  1. Google Gemini          -> story with dialogue, title, description, hashtags
  2. Cloudflare Workers AI  -> realistic, cinematic pictures (same characters in every scene)
  3. Microsoft Edge voices  -> narrator + a different voice for every character (gTTS backup)
  4. Built-in sound engine  -> wind, rain, thunder, heartbeat, footsteps, creaks... (no copyright)
  5. FFmpeg + OpenCV        -> moving picture layers, fog, grain, flicker, subtitles
  6. Facebook / YouTube APIs

Languages alternate: Hindi, Bengali, Hindi, ...

Secrets (GitHub > Settings > Secrets > Actions):
  GEMINI_API_KEY, CF_ACCOUNT_ID, CF_API_TOKEN, FB_PAGE_ID, FB_PAGE_TOKEN
Optional:
  PAGE_NAME_HI, PAGE_NAME_BN        page/channel name said at the end
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN   -> also upload to YouTube
  LANGUAGE=hi|bn (force), DRY_RUN=1 (don't post), MOCK=1 (offline test)
"""
import asyncio
import base64
import datetime as dt
import glob
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import wave

import requests
import numpy as np
import zerocost
zerocost.install()                                 # V8: no paid API can be called (see zerocost.py)
import extras
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ----------------------------------------------------------------- settings
W, H, FPS, SR = 1280, 720, 25, 44100
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
HISTORY = os.path.join(HERE, "history.json")
SFX_DIR = os.path.join(HERE, "sfx")          # optional: your own sounds, e.g. sfx/rain.mp3

MOCK = os.getenv("MOCK") == "1"
DRY_RUN = MOCK or os.getenv("DRY_RUN") == "1"

LANGS = {
    "hi": {
        "name": "Hindi", "script": "Devanagari",
        "font_family": "Noto Sans Devanagari", "font_glob": "NotoSansDevanagari",
        "male": ["hi-IN-MadhurNeural"], "female": ["hi-IN-SwaraNeural"],
        "narrator": ("hi-IN-MadhurNeural", "+2%", "-6Hz"), "gtts": "hi",
        "label": "भूतिया कहानी",
        "intro": "आज की डरावनी कहानी है... {title}।",
        "outro": "ऐसी और डरावनी कहानियों के लिए {page} को फ़ॉलो कर लीजिए। आज रात बत्ती बुझाकर मत सोइएगा... फिर मिलेंगे, अंधेरे में।",
        "outro_short": "आज रात बत्ती बुझाकर मत सोइएगा... फिर मिलेंगे, अंधेरे में।",
        "page_default": "हमारे पेज",
        "share_cta": "📌 हर दोपहर और रात नई डरावनी कहानी - पेज फ़ॉलो करके रखिए।",
        "ai_note": "🎨 यह कहानी और तस्वीरें AI की मदद से बनाई गई हैं। सब काल्पनिक है।",
        "ai_true": "🎨 यह कहानी हमें भेजी गई एक सच्ची घटना पर आधारित है (नाम और कुछ बातें बदली गई हैं); आवाज़ें और तस्वीरें AI की मदद से बनी हैं।",
        "badge": "रोज़ नई कहानी • फॉलो", "part": "भाग {n}",
        "outro_part1": "कहानी का अगला भाग जल्द ही आएगा... उसे मिस मत कीजिए, अभी {page} को फॉलो कीजिए।",
        "ch_intro": "शुरुआत", "ch_end": "अंत", "chapters": "⏱️ अध्याय",
        "cta": "पूरी कहानी का लिंक नीचे लिखा है 👇", "link_below": "पूरी कहानी का लिंक नीचे लिखा है", "follow": "फ़ॉलो कीजिए - हर रात नई डरावनी कहानी",
        "guess_card": "आपका जवाब क्या है? कमेंट में लिखिए 1 या 2 या 3", "core_tags": ["#BhootKiKahani", "#HindiHorrorStories", "#डरावनीकहानी", "#horrorstories"], "playlist": "भूतिया कहानियाँ - Hindi Horror Stories",
        "full_link": "👉 पूरी कहानी सुनने के लिए इस लिंक पर क्लिक करें:",
        "hp": "हेडफ़ोन लगाकर सुनिए",
        "find_ghost": "🔍 वीडियो की तस्वीरों में भूत कितनी बार छिपा था? ध्यान दिया? कमेंट में लिखिए!",
        "find_ghost_line": "और हाँ... इस वीडियो की तस्वीरों में वो भूत कुछ बार छिपा हुआ था। आपने कितनी बार देखा? कमेंट में ज़रूर बताइए।",
        "vote_line": "{q} अगर आप चाहते हैं {o1}, तो कमेंट में 1 लिखिए। और अगर {o2}, तो 2 लिखिए। आपके वोट से तय होगा कि अगले भाग में क्या होगा!",
        "ann1": "नई भूतिया कहानी", "ann_msg": "👻 {when} आ रही है नई भूतिया कहानी... हेडफ़ोन तैयार रखिए! 🎧🔔",
        "comp_title": "{m} मिनट की भूतिया कहानियाँ 👻 | हफ्ते की {n} कहानियाँ एक साथ", "comp_thumb": "{m} मिनट का डर",
        "bhairab": "भैरव ठाकुर का केस #{n}", "bhairab_pl": "भैरव ठाकुर के केस - Bhairab Thakur Cases",
        "karna": "कर्णपिशाचिनी #{n}", "karna_pl": "कर्णपिशाचिनी - Karna Pishachini",
        "taranath": "तारानाथ तांत्रिक #{n}", "taranath_pl": "तारानाथ तांत्रिक की कहानियाँ - Taranath Tantrik",
        "amavasya": "अमावस्या स्पेशल", "your_story": "📝 आपके साथ भी कभी कुछ अजीब हुआ है? अपनी सच्ची घटना कमेंट में #मेरी_कहानी लिखकर बताइए - हो सकता है अगली कहानी आपकी हो!",
        "reply_viewer": "🙏 आपकी भेजी हुई घटना पर आज की कहानी बनी है! देखिए और बताइए कैसी लगी 👻",
        "show_21": "रात का डर", "show_13": "दोपहर का डर",
        "title_21": "रात का डर... {title}।", "title_13": "दोपहर का डर... {title}।",
        "next_generic": "और कल रात... फिर आ रही है एक नई डरावनी कहानी, और गहरी, और अँधेरी। ज़रूर आइए।",
        "tonight_title": "और आज रात... आज की बड़ी कहानी, '{title}'। {hook} आधे घंटे की कहानी... लाइट बुझाकर सुनिए, मिस मत कीजिए।",
        "tonight_long": "और आज रात... आज की बड़ी कहानी, पूरे आधे घंटे की। लाइट बुझाइए, हेडफ़ोन लगाइए... मिस मत कीजिए।",
        "title_karna": "कर्णपिशाचिनी... {title}।", "title_classic": "मशहूर भूतिया कहानियाँ... {writer} की लिखी... '{title}'।",
        "open_21": "रात हो गई है... कमरे की बत्ती बुझा दीजिए, हेडफ़ोन कानों में लगा लीजिए... शुरू हो रहा है 'रात का डर'।",
        "open_13": "शुरू हो रहा है 'दोपहर का डर'... हेडफ़ोन लगा लीजिए... और अगर आप अकेले हैं, तो ज़रा संभलकर सुनिए।",
        "open_karna": "कर्णपिशाचिनी... वो आत्मा जो कान में हर सच फुसफुसा देती है... पर उसकी क़ीमत बहुत भयानक है।",
        "next_own": "और कल रात... '{title}'। {hook} कल रात, मिस मत कीजिए।",
        "next_classic": "कल रात... {writer} की मशहूर कहानी '{title}'। ज़रूर सुनिए।",
        "next_karna": "कल रात... कर्णपिशाचिनी का नया केस। वो फिर फुसफुसाएगी... ज़रूर आइए।",
        "guess_line": "रुकिए... एक पल यहीं रुकिए। आपको क्या लगता है? {q} एक, {o1}। दो, {o2}। तीन, {o3}। कमेंट में सिर्फ़ नंबर लिखिए - सही जवाब देने वालों का नाम अगले वीडियो में लिया जाएगा।",
        "at_13": "आज दोपहर पूरी कहानी", "at_21": "आज रात पूरी कहानी",
        "how_to_join": "आप भी इस कहानी का हिस्सा बनिए! कमेंट में जवाब दीजिए, जिनका जवाब सही होगा उनका नाम अगले वीडियो में लिया जाएगा। और अपनी सच्ची डरावनी घटना कमेंट में हैशटैग मेरी कहानी लिखकर भेजिए, सबसे अच्छी घटना पर आपके नाम के साथ कहानी बनेगी।",
        "shout_line": "पिछली कहानी में सही जवाब दिया था {names} ने। आप सबको बधाई!",
        "viewer_credit": "आज की ये कहानी हमें भेजी थी {name} ने। धन्यवाद {name}! आप भी अपनी घटना भेजिए।",
        "vote_thanks": "ये भाग आपके वोट से बना है, {names} ने यही चुना था। धन्यवाद!",
        "join_comment": "👇 कैसे हिस्सा लें:\n✅ सवाल का जवाब यहाँ कमेंट में लिखिए - सही जवाब देने वालों का नाम अगले वीडियो में!\n🗳️ वोट हो तो 1 या 2 लिखिए\n📝 अपनी सच्ची डरावनी घटना #मेरी_कहानी लिखकर भेजिए - अगली कहानी आपकी हो सकती है\n🔔 फॉलो कीजिए ताकि अगला भाग मिस न हो",
        "shout_comment": "🏆 पिछली कहानी के सही जवाब: {names} - बधाई!",
        "credit_comment": "📝 आज की कहानी भेजी: {name} 🙏",
        "vote_comment": "🗳️ इस भाग का अंत आपके वोट से तय हुआ - {names}, धन्यवाद!",
        "congrats_reply": "🏆 आपका जवाब सही था! आज के वीडियो में आपका नाम लिया गया है 👉 {link}",
    },
    "bn": {
        "name": "Bengali", "script": "Bengali",
        "font_family": "Noto Sans Bengali", "font_glob": "NotoSansBengali",
        "male": ["bn-IN-BashkarNeural", "bn-IN-BashkarNeural"],
        "female": ["bn-IN-TanishaaNeural", "bn-IN-TanishaaNeural"],
        "narrator": ("bn-IN-BashkarNeural", "+2%", "-6Hz"), "gtts": "bn",
        "label": "ভৌতিক গল্প",
        "intro": "আজকের ভৌতিক গল্প... {title}।",
        "outro": "এরকম আরও ভৌতিক গল্পের জন্য {page} ফলো করে রাখুন। আজ রাতে আলো নিভিয়ে ঘুমোবেন না যেন... আবার দেখা হবে, অন্ধকারে।",
        "outro_short": "আজ রাতে আলো নিভিয়ে ঘুমোবেন না যেন... আবার দেখা হবে, অন্ধকারে।",
        "page_default": "আমাদের পেজ",
        "share_cta": "📌 রোজ দুপুরে আর রাতে নতুন ভূতের গল্প - পেজটা ফলো করে রাখুন।",
        "ai_note": "🎨 এই গল্প ও ছবি AI-এর সাহায্যে তৈরি। সবকিছু কাল্পনিক।",
        "ai_true": "🎨 আমাদের কাছে আসা একটি সত্যি ঘটনা অবলম্বনে (নাম ও কিছু খুঁটিনাটি বদলানো); গলা ও ছবি AI-এর সাহায্যে তৈরি।",
        "badge": "রোজ নতুন গল্প • ফলো", "part": "পর্ব {n}",
        "outro_part1": "গল্পের পরের পর্ব আসছে কাল... আর রবিবার আসবে পুরো গল্পটা একসাথে। মিস করতে না চাইলে এখনই {page} ফলো করে রাখুন।",
        "ch_intro": "শুরু", "ch_end": "শেষ", "chapters": "⏱️ অধ্যায়",
        "cta": "পুরো গল্পের লিংক নিচের লেখায় 👇", "link_below": "পুরো গল্পের লিংক নিচের লেখায়", "follow": "ফলো করুন — রোজ রাতে নতুন ভূতের গল্প",
        "guess_card": "আপনার উত্তর কী? কমেন্টে লিখুন ১ বা ২ বা ৩", "core_tags": ["#ভূতেরগল্প", "#BengaliHorrorStory", "#BhuterGolpo", "#ভৌতিকগল্প", "#horrorstories"], "playlist": "ভৌতিক গল্প - Bengali Horror Stories",
        "full_link": "👉 পুরো গল্প শুনতে ক্লিক করুন এই লিংকে:",
        "hp": "হেডফোন পরে শুনুন",
        "find_ghost": "🔍 ভিডিওর ছবিগুলোতে ভূতটা কতবার লুকিয়ে ছিল? খেয়াল করেছেন? কমেন্টে লিখুন!",
        "find_ghost_line": "আর হ্যাঁ... এই ভিডিওর ছবিগুলোর মধ্যে সেই ভূত কয়েকবার লুকিয়ে ছিল। আপনি কতবার দেখেছেন? কমেন্টে অবশ্যই জানাবেন।",
        "vote_line": "{q} যদি চান {o1}, কমেন্টে লিখুন ১। আর যদি চান {o2}, লিখুন ২। আপনাদের ভোটেই ঠিক হবে পরের পর্বে কী হবে!",
        "ann1": "নতুন ভৌতিক গল্প", "ann_msg": "👻 {when} আসছে নতুন ভৌতিক গল্প... হেডফোন রেডি রাখুন! 🎧🔔",
        "comp_title": "{m} মিনিটের ভূতের গল্প 👻 | সপ্তাহের সেরা {n}টি গল্প একসাথে", "comp_thumb": "{m} মিনিটের ভয়",
        "bhairab": "ভৈরব ঠাকুরের কেস #{n}", "bhairab_pl": "ভৈরব ঠাকুরের কেস - Bhairab Thakur Cases",
        "karna": "কর্ণপিশাচিনী #{n}", "karna_pl": "কর্ণপিশাচিনী - Karna Pishachini",
        "taranath": "তারানাথ তান্ত্রিক #{n}", "taranath_pl": "তারানাথ তান্ত্রিকের গল্প - Taranath Tantrik",
        "amavasya": "অমাবস্যার স্পেশাল", "your_story": "📝 আপনার জীবনেও কি কখনো অদ্ভুত কিছু ঘটেছে? সত্যি ঘটনাটা কমেন্টে #আমার_গল্প লিখে জানান - পরের গল্পটা হয়তো আপনারই!",
        "reply_viewer": "🙏 আপনার পাঠানো ঘটনা নিয়েই আজকের গল্প! দেখে জানাবেন কেমন লাগল 👻",
        "show_21": "রাতের ভয়", "show_13": "দুপুরের ভয়",
        "title_21": "রাতের ভয়... {title}।", "title_13": "দুপুরের ভয়... {title}।",
        "next_generic": "আর কাল রাতে... আবার আসছে নতুন এক ভয়ের গল্প, আরও গভীর, আরও অন্ধকার। অবশ্যই আসবেন।",
        "tonight_title": "আর আজ রাতে... আজকের বড় গল্প, '{title}'। {hook} লম্বা গল্প... আলো নিভিয়ে শুনবেন, মিস করবেন না।",
        "tonight_long": "আর আজ রাতে... আজকের বড় গল্প। আলো নিভিয়ে, হেডফোন কানে দিয়ে... অবশ্যই শুনবেন।",
        "title_karna": "কর্ণপিশাচিনী... {title}।", "title_classic": "বিখ্যাত ভূতের গল্প... {writer} লেখা... '{title}'।",
        "open_21": "রাত নামল... ঘরের আলোটা নিভিয়ে দিন, হেডফোনটা কানে দিন... শুরু হচ্ছে 'রাতের ভয়'।",
        "open_13": "শুরু হচ্ছে 'দুপুরের ভয়'... হেডফোনটা কানে দিন... আর যদি একা থাকেন, তাহলে একটু সাবধানে শুনবেন।",
        "open_karna": "কর্ণপিশাচিনী... যে আত্মা কানে কানে সব সত্যি বলে দেয়... কিন্তু তার দাম বড় ভয়ঙ্কর।",
        "next_own": "আর কাল রাতে... '{title}'। {hook} কাল রাতে, মিস করবেন না।",
        "next_classic": "কাল রাতে... {writer} বিখ্যাত গল্প '{title}'। অবশ্যই শুনবেন।",
        "next_karna": "কাল রাতে... কর্ণপিশাচিনীর নতুন কেস। সে আবার কানে কানে ফিসফিস করবে... অবশ্যই আসবেন।",
        "guess_line": "দাঁড়ান... এক মুহূর্ত এখানে থামুন। আপনার কী মনে হয়? {q} এক, {o1}। দুই, {o2}। তিন, {o3}। কমেন্টে শুধু নম্বরটা লিখুন - যাঁদের উত্তর ঠিক হবে, পরের ভিডিওতে তাঁদের নাম বলা হবে।",
        "at_13": "আজ দুপুরে পুরো গল্প", "at_21": "আজ রাতে পুরো গল্প",
        "how_to_join": "আপনিও এই গল্পের অংশ হয়ে উঠুন! কমেন্টে উত্তর দিন, যাঁদের উত্তর ঠিক হবে পরের ভিডিওতে তাঁদের নাম বলা হবে। আর আপনার জীবনের সত্যি ভৌতিক ঘটনা কমেন্টে হ্যাশট্যাগ আমার গল্প লিখে পাঠান, সেরা ঘটনা নিয়ে আপনার নাম সহ গল্প হবে।",
        "shout_line": "আগের গল্পে ঠিক উত্তর দিয়েছিলেন {names}। আপনাদের সবাইকে অভিনন্দন!",
        "viewer_credit": "আজকের এই গল্পটা আমাদের পাঠিয়েছিলেন {name}। ধন্যবাদ {name}! আপনিও আপনার ঘটনা পাঠান।",
        "vote_thanks": "এই পর্ব তৈরি হয়েছে আপনাদের ভোটে, {names} এটাই বেছে নিয়েছিলেন। ধন্যবাদ!",
        "join_comment": "👇 কীভাবে অংশ নেবেন:\n✅ প্রশ্নের উত্তর এখানে কমেন্টে লিখুন - ঠিক উত্তরদাতাদের নাম পরের ভিডিওতে!\n🗳️ ভোট থাকলে ১ বা ২ লিখুন\n📝 আপনার সত্যি ভৌতিক ঘটনা #আমার_গল্প লিখে পাঠান - পরের গল্পটা আপনার হতে পারে\n🔔 ফলো করে রাখুন, পরের পর্ব যেন মিস না হয়",
        "shout_comment": "🏆 আগের গল্পের ঠিক উত্তর: {names} - অভিনন্দন!",
        "credit_comment": "📝 আজকের গল্প পাঠিয়েছেন: {name} 🙏",
        "vote_comment": "🗳️ এই পর্বের শেষ ঠিক হয়েছে আপনাদের ভোটে - {names}, ধন্যবাদ!",
        "congrats_reply": "🏆 আপনার উত্তর ঠিক ছিল! আজকের ভিডিওতে আপনার নাম বলা হয়েছে 👉 {link}",
    },
}

THEMES = [
    # haunted places
    "a closed cinema hall that still shows a film at midnight", "a hill-station hotel room number 13",
    "an IT office on the 14th floor during the night shift", "an old lighthouse on the Odisha coast",
    "a tea-garden bungalow in Darjeeling fog", "a jute mill closed for 30 years", "a burnt village theatre stage",
    "a hospital morgue during a power cut", "a girls' hostel and the room no one takes",
    # objects and curses
    "a cursed silver anklet bought at a village fair", "an old harmonium that plays by itself",
    "a photo album with one face that keeps moving", "a wedding saree from a dead bride's trunk",
    "a pocket watch that stops at the time of a death", "a well-water mirror that shows the future",
    # people and spirits
    "a tantrik's revenge on a greedy landlord", "a ghost that comes back every Amavasya",
    "twin sisters, one of them died years ago", "a postman delivering letters from the dead",
    "a taxi driver's strangest passenger in heavy rain", "a child's imaginary friend who is not imaginary",
    "the possessed doll of a zamindar's daughter", "a cremation-ground caretaker's last night",
    "a wedding procession of ghosts on a lonely road", "a fisherman and the woman who walks on water",
    "a chudail with backward feet on the village road at night", "a brahmadaitya living in an old bel tree",
    "a shankchunni (শাঁকচুন্নি) who wants to become a married woman", "nishi daak - a voice at midnight calling your name",
    "a mechho bhoot who steals fish from the fishermen", "a pishach in the cremation ground (shamshan)",
    "a vetal hanging from a tree in the forest", "a headless ghost (skandhakata) near the railway line",
    "a daayan who takes children's shadows", "a ghost bride in a red saree on the highway",
    "a haunted zamindar bari in a Bengal village", "an old British-era dak bungalow in the hills",
    "a Kolkata tram depot after the last tram", "a Rajasthan stepwell (baori) at night",
    "a Kuldhara-like deserted village", "a Purulia forest guest house",
    "a Sundarbans boat trip and the jungle spirit", "a ghost who asks for a lift at midnight",
    "an old haveli where a lamp lights itself every night", "an abandoned railway station and the last train",
    "a village well that whispers names", "a lonely highway dhaba after midnight",
    "a hostel room that is always cold", "a huge banyan tree at the edge of the village",
    "a boat ride across the river on a moonless night", "an ancestral house during the monsoon",
    "a school after everyone has gone home", "a forest bungalow with a locked room",
    "an old photo studio and a photograph that changes", "a night bus with one extra passenger",
    "a wedding house where one guest has no shadow", "a hospital night shift",
    "a doll found in an old trunk", "a radio that plays a station that closed years ago",
    "a fisherman's village and a voice from the water", "a temple bell that rings at 3 am",
    "a new flat in an old building", "a mirror bought from a house auction",
]

SOUND_TAGS = ["wind", "rain", "thunder", "crickets", "owl", "heartbeat", "footsteps", "creak",
              "whisper", "clock", "howl", "drip", "knock", "scare_hit"]
MOODS = ["calm", "creepy", "tense", "scare", "sad"]
EMOTIONS = ["normal", "whisper", "scared", "shout", "angry", "sad", "crying", "eerie", "calm"]

ART_STYLE = ("cinematic photorealistic film still, horror movie atmosphere, dark moody low-key lighting, "
             "cold blue and green tones with warm lamp light, light fog, realistic Indian people and places, "
             "35mm photo, shallow depth of field, highly detailed, eerie but not gory, no blood, no gore, "
             "no text, no letters, no watermark")


def cartoon25d_on():
    """True 2.5D Illustrated Cartoon Engine (zero-cost, story-matched 2.5D scenes).
    Active by default for normal runs (unless CARTOON_25D=0 or ANIM_MODE is cartoon/character)."""
    try:
        import cartoon25d
        return cartoon25d.active(env)
    except Exception:
        return False


def active_art_style():
    if cartoon25d_on():
        try:
            import cartoon25d
            return cartoon25d.CARTOON25D_STYLE
        except Exception:
            pass
    return ART_STYLE


def _enhance_tvtoon_episode(tv_ep, story):
    """Upgrade every tvtoon scene using the Production Assistant blueprint + full story text:
      * builds whatever location, room, vehicle (cycle, bike, toto with driver, auto, bus with window lean-out,
        tram, train, boat, palki), and props the story mentions
      * schedules every story movement & gesture (walk, run, sit, stand, jump, dance, fall, bow, look_back,
        point, namaste, wave, think, shrug, scared) on the exact speaker at the exact beat
      * turns characters face-to-face during dialogue (`talk_view = side`) with natural hair wind (`chul norbe`)."""
    if not isinstance(tv_ep, dict):
        return
    try:
        from tvtoon import characters as CH
        lib = CH.library()
    except Exception:
        lib = []
    story_scenes = story.get("scenes") or []
    valid_locs = {
        "ghar", "village_courtyard", "shmashan", "bansh_bon", "pukur_ghat", "station", "village_road",
        "city_street", "boat", "market", "temple", "mountain", "seaside", "school", "train_inside",
        "bus_inside", "tram_inside",
    }
    valid_acts = {"jump", "dance", "fall", "bow", "nod", "shake"}
    valid_gest = {"point", "namaste", "wave", "think", "shrug", "scared", "hips", "arms_crossed", "clap"}

    for i, sc in enumerate(tv_ep.get("scenes") or []):
        w = sc.setdefault("world", {})
        w["_talk_view"] = "side"
        s_raw = story_scenes[i] if i < len(story_scenes) else {}
        pspec = s_raw.get("production_spec") if isinstance(s_raw.get("production_spec"), dict) else {}
        w["_wind"] = max(0.95, float(pspec.get("hair_wind") or w.get("_wind", 0.4)))
        if pspec.get("location_id") in valid_locs:
            sc["location"] = pspec["location_id"]
        if pspec.get("room_kind") and sc.get("location") == "ghar":
            w["kind"] = pspec["room_kind"]
        if isinstance(pspec.get("hour"), (int, float)):
            w["hours"] = [[0, float(pspec["hour"])]]
        if pspec.get("props"):
            w["_story_props"] = [str(p_)[:60] for p_ in pspec["props"][:8]]

        hay = " ".join(
            [str(s_raw.get("place", "")), str(s_raw.get("action", "")), str(pspec.get("vehicle", ""))]
            + [str(p_) for p_ in (pspec.get("props") or [])]
            + [f"{ln.get('text', '')} {ln.get('en', '')} {ln.get('action', '')}" for ln in (s_raw.get("lines") or [])]
        ).lower()

        cast_list = [c for c in (sc.get("cast") or []) if not c.get("extra")]
        beats = sc.setdefault("beats", [])
        already_riding = any("ride" in b or "sit" in b for b in beats)

        # Position standing characters on left/right facing each other for natural face-to-face dialogue
        if len(cast_list) >= 2 and not already_riding and not sc.get("vehicles"):
            cast_list[0]["x"] = 1360
            cast_list[0]["facing"] = "right"
            cast_list[1]["x"] = 1860
            cast_list[1]["facing"] = "left"

        # Inject line-by-line movements & gestures extracted by the Production Assistant
        line_specs = pspec.get("line_specs") if isinstance(pspec.get("line_specs"), list) else []
        if line_specs and not already_riding:
            say_indices = [bi for bi, b in enumerate(beats) if "say" in b]
            extra_beats = []
            for ls_item in line_specs:
                li = ls_item.get("line")
                if not isinstance(li, int) or not (0 <= li < len(say_indices)):
                    continue
                b_say = beats[say_indices[li]]
                who_id = b_say.get("who")
                if not who_id:
                    continue
                t_at = float(b_say.get("at", 0.5))
                mv = str(ls_item.get("movement") or "").lower()
                gs = str(ls_item.get("gesture") or "").lower()
                if mv in ("walk", "run"):
                    cur_x = next((float(c.get("x", 1500)) for c in cast_list if c["id"] == who_id), 1500.0)
                    tgt_x = cur_x + (220.0 if cur_x < 1600 else -220.0)
                    extra_beats.append({"who": who_id, "walk_to": tgt_x, "gait": mv, "at": t_at, "with_prev": True})
                elif mv == "look_back":
                    extra_beats.append({"who": who_id, "look_back": 1.6, "at": t_at, "with_prev": True})
                elif mv in valid_acts:
                    extra_beats.append({"who": who_id, "act": mv, "at": t_at, "with_prev": True})
                if gs in valid_gest:
                    b_say["gesture"] = gs
            if extra_beats:
                beats.extend(extra_beats)

        if sc.get("vehicles") or sc.get("location") == "boat" or not cast_list:
            continue

        veh_pref = str(pspec.get("vehicle") or "").lower()
        veh_kind = veh_pref if veh_pref in ("cycle", "bike", "toto", "auto", "bus", "tram", "train") else None

        if not veh_kind:
            continue

        sc["location"] = "city_street" if any(k in hay for k in ("kolkata", "city", "street", "কলকাতা", "শহর")) else "village_road"
        vid = f"veh_{i}"
        sc["vehicles"] = [{"id": vid, "kind": veh_kind, "x": 880, "facing": 1.0}]
        clean_beats = [b for b in beats if not any(k in b for k in ("sit", "walk_to", "ride", "drive_to"))]
        ride_beats = []
        if veh_kind == "cycle":
            ride_beats.append({"who": cast_list[0]["id"], "ride": vid, "seat": 0, "at": 0.0})
            w["_wind"] = 1.65
        elif veh_kind == "bike":
            ride_beats.append({"who": cast_list[0]["id"], "ride": vid, "seat": 0, "at": 0.0})
            if len(cast_list) >= 2:
                ride_beats.append({"who": cast_list[1]["id"], "ride": vid, "seat": 1, "at": 0.0})
            w["_wind"] = 1.75
        elif veh_kind in ("toto", "auto"):
            used_ids = {c["id"].split("__")[0] for c in cast_list}
            drv = next((x for x in ("haripada", "gopal_kaku", "shibu_dadu") if x in lib and x not in used_ids), None)
            if drv:
                sc["cast"].append({"id": drv, "x": 880, "name_bn": "টোটো চালক" if veh_kind == "toto" else "অটো চালক"})
                ride_beats.append({"who": drv, "ride": vid, "seat": 0, "at": 0.0})
                for si_seat, c_p in enumerate(cast_list[:2], start=1):
                    ride_beats.append({"who": c_p["id"], "ride": vid, "seat": si_seat, "at": 0.0})
            else:
                for si_seat, c_p in enumerate(cast_list[:3]):
                    ride_beats.append({"who": c_p["id"], "ride": vid, "seat": si_seat, "at": 0.0})
            w["_wind"] = 1.55
        elif veh_kind in ("bus", "tram"):
            lean = bool(pspec.get("lean_out_window")) or any(
                k in hay for k in ("জানলা", "জানালা", "window", "মুখ বাড়িয়ে", "বাইরে তাকিয়ে", "खिड़की")
            )
            for si_seat, c_p in enumerate(cast_list[:3]):
                rb = {"who": c_p["id"], "ride": vid, "seat": si_seat, "at": 0.0}
                if si_seat == 0 and lean:
                    c_p["lean_out"] = True
                    rb["lean_out"] = True
                ride_beats.append(rb)
            w["_wind"] = 1.65 if lean else 1.25

        drive_beat = {"vehicle": vid, "drive_to": 2380, "sec": "end", "at": 0.0, "background": True}
        sc["beats"] = ride_beats + [drive_beat] + clean_beats


def log(*a):
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}]", *a, flush=True)
    msg = " ".join(str(x) for x in a)
    if any(k in msg for k in ("skipped", "FAILED", "STOPPED", "failed")):
        extras.note_issue(msg.strip())


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd[:3])}...\n{r.stderr[-2000:]}")
    return r.stdout


def env(name):
    return (os.getenv(name) or "").strip()


def need_env(name):
    v = env(name)
    if not v:
        sys.exit(f"ERROR: secret {name} is missing. Add it in GitHub > Settings > Secrets > Actions.")
    return v


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "default=nw=1:nk=1", path]).strip())


def ascii_text(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\x20-\x7E]", " ", str(s))).strip()


# ----------------------------------------------------------------- history
def load_history():
    try:
        with open(HISTORY, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


# cron-job.org starts each video about 1 hour before it should be online (India time):
# (start hour, start minute, the hour the video should be out)
MORNING, NOON, EVENING = 10, 14, 20     # 2 PM and 8 PM ~22-minute stories; the morning run makes their teasers
TRIGGERS = [(6, 0, MORNING), (10, 0, NOON), (15, 30, EVENING)]   # earliest start for each (cron-job.org: 3-4 h before)
SLOTS = (MORNING, NOON, EVENING)

# ---- the weekly programme: every day and time has its own kind of story (like a TV channel)
HORROR_CATS = {
    "gram": {"bn": "গ্রামবাংলার ভূত", "hi": "गाँव का भूत", "about": "a Bengal VILLAGE ghost story with the real folk "
             "ghosts of Bengal (shankchunni, brahmadaitya, petni, mamdo, skondhokata, nishi, ekanore, mechho, gechho "
             "bhoot...) exactly as the village belief describes them",
             "themes": ["a shankchunni (শাঁকচুন্নি) who wants to become a married woman",
                        "nishi daak - a voice at midnight calling your name", "the brahmadaitya of the old bel tree",
                        "a mechho bhoot who steals fish from the fisherman's boat at night",
                        "the headless skondhokata on the railway line by the paddy fields",
                        "kanabhulo - the ghost that makes a man lose his way in the fields all night",
                        "the petni in the tamarind tree behind the village school",
                        "a gechho bhoot in the giant banyan near the burning ghat",
                        "the old zamindar's pond where no one bathes after dusk",
                        "a village wedding night and the bride who was not the bride"]},
    "shohor": {"bn": "শহরের আতঙ্ক", "hi": "शहर का डर", "about": "an URBAN horror in Kolkata / a big Indian city today "
               "(phones, metro, flats, hostels, night shifts) - the supernatural inside very modern ordinary life. "
               "Viewers love places they know and use every day: set it at a familiar, NAMED Kolkata spot (a metro "
               "station, a Howrah/Sealdah local train, a ghat, an old north-Kolkata para, a hospital, a flyover, a mall "
               "basement) and make the place itself part of the fear",
               "themes": ["a boys' hostel room in north Kolkata that is always cheap", "the last metro train at Tollygunge",
                          "a night shift in an old government hospital", "a rented flat in Salt Lake with one locked room",
                          "an app cab ride at 2 AM on the EM Bypass", "a call-centre night shift on the 14th floor",
                          "an old single-screen cinema that shows one more show at midnight",
                          "a second-hand book from College Street with notes written by a dead man",
                          "a PG room where the previous girl left everything behind",
                          "a lift in an old north Kolkata building that stops at a floor that does not exist"]},
    # 28 Nov 2026 (owner: "many more kinds, what is watched on YouTube"): the kinds Bengali horror listeners search
    # for most (railway, hospital, hostel, highway, forest-camp, mind-games, regional folk) - each with its own world
    # ---- owner 29 Nov 2026: still more kinds, so that no two weeks feel alike
    "digital": {"bn": "মোবাইলের ভয়", "hi": "मोबाइल का डर", "about": "a MODERN DIGITAL horror - a WhatsApp message from "
                "a dead friend's number, a video call at 3 AM, a photo that changes in the gallery, a smart speaker, a "
                "live stream; today's Kolkata / small-town life; the phone is the door, never gore",
                "themes": ["the WhatsApp group where a dead member still types", "a video call from my own number",
                           "the voice note that records the room after I left", "the gallery photo with one more person each day",
                           "a delivery app order for a flat that burned down", "the live stream that nobody ended",
                           "the old phone bought second-hand with its owner's alarms", "the location share of a missing girl"]},
    "office": {"bn": "অফিসের রাত", "hi": "ऑफिस की रात", "about": "an OFFICE / night-shift horror - an IT park, a call "
               "centre, a bank's strong room, an old government record room, a newspaper press at night; real work "
               "routine (shifts, deadlines, the guard, the lift, the server room)",
               "themes": ["the night shift at the call centre and the caller who knows my name",
                          "the record room of the old collectorate", "the lift of the empty IT tower at 2 AM",
                          "the bank strong room's ledger that writes itself", "the newspaper press's last edition",
                          "the security guard's register of a closed factory", "the overtime nobody approved"]},
    "nodi": {"bn": "নদী-ঘাটের ভয়", "hi": "नदी-घाट का डर", "about": "a RIVER horror of Bengal - a ferry ghat, a char "
             "island, a fishing boat on the Padma / Hooghly / Rupnarayan, a cremation ghat, the monsoon flood; the "
             "boatmen's beliefs (mechho bhoot, the river's call) are part of it",
             "themes": ["the last ferry with one passenger too many", "the boatman who refuses the north bank after dark",
                        "a fisherman's net brings up a bride's bangles", "the char island that is there only in the flood",
                        "the cremation ghat's night keeper", "the river that calls a name in the fog"]},
    "biye": {"bn": "বিয়েবাড়ির ভয়", "hi": "शादी के घर का डर", "about": "a WEDDING-HOUSE horror - the gaye holud, the "
             "night before the wedding, the bride's old house, the borjatri bus, the bou-bhat; the warmth and noise of a "
             "Bengali wedding against a quiet fear",
             "themes": ["the guest no family invited", "the old bride's trunk opened for the new bride",
                        "the borjatri bus that took a road not on any map", "the photographer's pictures of the empty chair",
                        "the bou-bhat cook who cooks for one more", "the conch shell that blows by itself at midnight"]},
    "pahar": {"bn": "পাহাড়ের ভয়", "hi": "पहाड़ का डर", "about": "a HILLS horror - a Darjeeling / Kalimpong / Sikkim "
              "homestay, a tea-garden bungalow, a mountain road in the fog, a monastery, an old British cemetery; local "
              "hill beliefs told with respect",
              "themes": ["the homestay room the owner never rents", "the tea-garden bungalow's old manager",
                         "the fog road and the hitch-hiker in a school uniform", "the British cemetery's newest grave",
                         "the toy train's empty compartment", "the monastery bell that rings at the wrong hour"]},
    "rail": {"bn": "রেলের ভয়", "hi": "रेल का डर", "about": "a RAILWAY horror - a lonely station, the last local, a "
             "level crossing, a signal cabin, an abandoned line or a night express in Bengal; the railway's own world "
             "(timetables, signal lamps, the guard, the gangman) is part of the fear",
             "themes": ["the last local that stops at a station closed years ago", "a signalman's night in a cabin by the "
                        "paddy fields", "a passenger who gets on at every station but never gets off",
                        "the waiting room of a junction at 2 AM", "the gangman who walks the line after the accident",
                        "a level-crossing gate that comes down by itself", "a goods train with one lit compartment",
                        "the ticket checker who checks the tickets of the dead", "a station master's last night duty",
                        "the abandoned narrow-gauge line in the hills"]},
    "hospital": {"bn": "হাসপাতালের রাত", "hi": "अस्पताल की रात", "about": "a HOSPITAL night-duty horror - a nurse, a "
                 "junior doctor, a ward boy or a patient's relative in a government hospital, a nursing home or a "
                 "morgue at night; real hospital routine, never gore",
                 "themes": ["the patient in bed 13 who was discharged last year", "a junior doctor's first night in the "
                            "old ward", "the lift that stops at the closed floor", "a nurse hears the call bell of an "
                            "empty cabin", "the morgue attendant's ledger", "the night the generator failed",
                            "an old ambulance that brings no patient", "the children's ward and the lullaby",
                            "the X-ray that shows someone standing behind", "the relative who waits on the bench every night"]},
    "hostel": {"bn": "হস্টেল-মেসের ভূত", "hi": "हॉस्टल का भूत", "about": "a HOSTEL / MESS horror - students or young "
               "workers in a college hostel, a boys' or girls' mess or a PG in Kolkata or a district town; friendship, "
               "pranks, exams, a room nobody takes",
               "themes": ["room 17 that the hostel never gives anyone", "the senior who still comes to the ragging night",
                          "a mess cook who cooks for one more person", "the exam-night study group of five that became six",
                          "a girls' hostel and the warden's rule after 10 PM", "the roof where the old student fell",
                          "the voice in the common bathroom", "a PG landlady's locked room", "the hostel's old register",
                          "the friend who left the group chat a year ago and still writes"]},
    "highway": {"bn": "হাইওয়ের রাত", "hi": "हाईवे की रात", "about": "a HIGHWAY / night-road horror - a truck driver, a "
                "bike rider, a taxi or a lorry dhaba on a national highway or a lonely district road at night",
                "themes": ["the hitch-hiker on NH-34 at midnight", "a dhaba that is open only after 2 AM",
                           "the milestone that shows the same distance all night", "a truck driver's helper who saw a "
                           "wedding party on the road", "the ambulance siren behind the bike", "the toll booth on an "
                           "old road", "a taxi booked by a dead passenger", "the bridge where the headlights die",
                           "the petrol pump attendant's night shift", "a broken-down bus and the village nobody knows"]},
    "jongol": {"bn": "জঙ্গলের ভয়", "hi": "जंगल का डर", "about": "a FOREST / TRAVEL horror - a trek, a forest bungalow, "
               "a camp or a jungle village in the Sundarbans, the Dooars, Jhargram, Purulia or the hills; the forest "
               "and its rules are the fear",
               "themes": ["a forest bungalow's caretaker and his one rule", "the Sundarbans boat and Bonbibi's warning",
                          "a trek group that counts one more at night", "the Dooars tea garden and the elephant path",
                          "the Jhargram sal forest and the drum at midnight", "a camp fire and the voice from the trees",
                          "the hill homestay's locked attic", "a wildlife photographer's last pictures",
                          "the forest guard's tower", "a river island that is not on the map"]},
    "manosik": {"bn": "মনের ভয় (সাসপেন্স)", "hi": "मन का डर (सस्पेंस)", "about": "a PSYCHOLOGICAL suspense-horror - is "
                "it a ghost or the mind? Slow dread, an unreliable feeling, a real explanation that is almost there, and "
                "one last line that leaves the listener unsure; no cheap jump scares",
                "themes": ["a man who hears his own voice on the phone", "the photo that changes a little every day",
                           "a wife who sets one more plate at dinner", "the mirror that is one second late",
                           "a writer whose diary writes back", "the neighbour who knows tomorrow",
                           "the dream that comes true every Thursday", "a lift that always goes to the 9th floor",
                           "the voice notes from a number that does not exist", "the house that is a little bigger inside"]},
    "lokkotha": {"bn": "লোককথার অপদেবতা", "hi": "लोककथा के प्रेत", "about": "a FOLKLORE horror of a REGION of Bengal "
                 "(Purulia, Bankura, Birbhum, Sundarbans, North Bengal, Medinipur) with its own local spirit, rite, "
                 "song or festival - told exactly as the local belief has it, with respect",
                 "themes": ["the Bhadu song that someone answers from the dark", "a Purulia chhau mask that must not be "
                            "worn after the festival", "Bonbibi and Dakshin Rai in a Sundarbans honey trip",
                            "the dokra artisan's village and the clay figure", "a Birbhum baul's last song",
                            "the Tusu festival night in a Bankura village", "a Medinipur pattachitra that tells the future",
                            "the North Bengal Mech village and the river spirit", "the gajan festival and the sannyasi "
                            "who never ate", "a jhumur singer's voice in the empty field"]},
    "jayga": {"bn": "ভুতুড়ে জায়গা", "hi": "भुतहा जगहें", "about": "a story set in a REAL place of India famous for "
              "ghost legends (its real history and legend researched, then a believable dramatized story there)",
              "themes": ["Dow Hill and the Victoria Boys' School road in Kurseong", "Begunkodor railway station in Purulia",
                         "Putulbari in north Kolkata", "the old Nimtala burning ghat at night", "Bhangarh fort in Rajasthan",
                         "Kuldhara, the deserted village of Rajasthan", "an old rajbari of Nadia", "Lambi Dehar mines near Mussoorie",
                         "the Writers' Building corridors at night", "the abandoned sanatorium on a foggy hilltop near Kurseong"]},
    "sotti": {"bn": "সত্যি ঘটনা", "hi": "सच्ची घटना", "about": "a 'TRUE EXPERIENCE' story told like a real person's "
              "own account (first person, exact dates, places and small real details), believable and unsettling",
              "themes": ["what happened on my first night duty as a young doctor", "my grandmother's house in the village",
                         "the night bus from Siliguri", "the old photograph in my new office", "a phone call from my dead friend",
                         "the room above ours in the rented house", "what I saw at the ghat on Mahalaya morning",
                         "a weekend trip to a forest bungalow in Purulia"]},
    "tantrik": {"bn": "তারানাথ তান্ত্রিক", "hi": "तारानाथ तांत्रिक", "about": "a Taranath Tantrik story", "special": "taranath"},
    "rohoshyo": {"bn": "ভৈরব ঠাকুরের কেস", "hi": "भैरव ठाकुर का केस", "about": "a Bhairab Thakur mystery-horror case",
                 "special": "bhairab", "parts": 2},
    "karna": {"bn": "কর্ণপিশাচিনী", "hi": "कर्णपिशाचिनी", "about": "the Karna Pishachini series", "special": "karna",
              "parts": 2},
    "classic": {"bn": "বিখ্যাত লেখকের গল্প", "hi": "मशहूर लेखक की कहानी", "about": "a famous writer's ghost story",
                "special": "classic"},
    # v80: our five new horror series take turns on these nights (see NEW_SERIES)
    "notun": {"bn": "রাতের সিরিজ", "hi": "रात की सीरीज़", "about": "one of our own horror series", "special": "notun"},
}
HORROR_GRID = {   # weekday (0 = Monday): category at 10 AM, 2 PM, 8 PM
    0: ("gram", "shohor", "rohoshyo"), 1: ("jayga", "gram", "karna"), 2: ("shohor", "sotti", "tantrik"),
    3: ("gram", "jayga", "notun"), 4: ("sotti", "shohor", "karna"), 5: ("jayga", "gram", "notun"),
    6: ("shohor", "sotti", "classic"),
}
BN_DAYS = ["সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার", "রবিবার"]
HI_DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]
SLOT_WORD = {"bn": {MORNING: "সকালে", NOON: "দুপুরে", EVENING: "রাতে"},
             "hi": {MORNING: "सुबह", NOON: "दोपहर", EVENING: "रात"}}
SHOW_NAME = {"bn": {MORNING: "সকালের ভয়", NOON: "দুপুরের ভয়", EVENING: "রাতের ভয়"},
             "hi": {MORNING: "सुबह का डर", NOON: "दोपहर का डर", EVENING: "रात का डर"}}


NEW_PLAIN = ("rail", "hospital", "hostel", "highway", "jongol", "manosik", "lokkotha", "digital", "office", "nodi", "biye",
             "pahar")
HORROR_GRID_B = {  # 28 Nov 2026: every other week the new kinds (a channel whose uploads all look alike loses viewers
    # and is at risk as 'repetitive content' - the series stay on their evenings)
    0: ("rail", "rail", "rohoshyo"), 1: ("hospital", "hospital", "karna"), 2: ("lokkotha", "lokkotha", "tantrik"),
    3: ("hostel", "hostel", "notun"), 4: ("highway", "highway", "manosik"), 5: ("jongol", "jongol", "notun"),
    6: ("sotti", "sotti", "classic"),
}
HORROR_GRID_C = {  # 29 Nov 2026: the even weeks take turns between B and C (four weeks, three different programmes)
    0: ("digital", "digital", "rohoshyo"), 1: ("office", "office", "karna"), 2: ("nodi", "nodi", "tantrik"),
    3: ("biye", "biye", "notun"), 4: ("pahar", "pahar", "manosik"), 5: ("hospital", "hospital", "notun"),
    6: ("sotti", "sotti", "classic"),
}


def category_of(slot_hour, day=None):
    day = dt.datetime.now(extras.IST) if day is None else day
    k = SLOTS.index(slot_hour) if slot_hour in SLOTS else 2
    wk_ = day.isocalendar()[1]
    grid = ((HORROR_GRID_C if wk_ % 4 == 2 else HORROR_GRID_B) if (env("NEW_KINDS") != "0" and wk_ % 2 == 0)
            else HORROR_GRID)
    return grid[day.weekday()][k]


def when_words(lang, slot_hour, days_ahead):
    lw = SLOT_WORD.get(lang, SLOT_WORD["bn"])[slot_hour]
    if days_ahead == 0:
        return ("আজ " if lang == "bn" else "आज ") + lw
    if days_ahead == 1:
        return ("কাল " if lang == "bn" else "कल ") + lw
    wd = (dt.datetime.now(extras.IST) + dt.timedelta(days=days_ahead)).weekday()
    return (BN_DAYS if lang == "bn" else HI_DAYS)[wd] + " " + lw


def next_time_of(cat, slot_hour):
    """when this category comes next (after the current slot): (days_ahead, slot)"""
    now = dt.datetime.now(extras.IST)
    start = SLOTS.index(slot_hour) + 1 if slot_hour in SLOTS else 3
    for d in range(0, 8):
        day = now + dt.timedelta(days=d)
        for k in range(start if d == 0 else 0, 3):
            if SLOTS[k] == MORNING and env("MORNING_TEASERS") != "0":
                continue                              # no morning story any more (the morning has teasers)
            if category_of(SLOTS[k], day) == cat:
                return d, SLOTS[k]
    return 7, slot_hour


def next_slot_of(slot_hour):
    """the very next video: (days_ahead, slot, category)"""
    now = dt.datetime.now(extras.IST)
    k = SLOTS.index(slot_hour) if slot_hour in SLOTS else 2
    k0 = 1 if env("MORNING_TEASERS") != "0" else 0    # the first story of a day: 2 PM (the morning has the teasers)
    if k < 2:
        k = max(k + 1, k0)
        return 0, SLOTS[k], category_of(SLOTS[k], now)
    return 1, SLOTS[k0], category_of(SLOTS[k0], now + dt.timedelta(days=1))
SLOT = None


def recently_posted(history, hours):
    """True if a video was posted in the last few hours (so a backup run must not post a second one)."""
    for h in history[-3:]:
        if h.get("kind") == "compilation":
            continue
        try:
            t = dt.datetime.fromisoformat(str(h.get("date", "")))
            if t.tzinfo is None:
                t = t.replace(tzinfo=dt.timezone.utc)
            if dt.datetime.now(dt.timezone.utc) - t < dt.timedelta(hours=hours):
                return True
        except Exception:
            pass
    return False


def save_history(items):
    with open(HISTORY, "w", encoding="utf-8") as f:
        json.dump(items[-200:], f, ensure_ascii=False, indent=1)


NO_BAIT = os.getenv("COMMENT_ASKS") != "1"    # v86: never "comment 1, 2 or 3 / write your answer" (it breaks the story
                                              # mid-way, and Facebook cuts the reach of such posts)


HORROR_WORD_RE = re.compile(
    r"bhoo?t|bhut|ভূত|ভুত|ভৌতিক|ভয়|bhoy|bhay|डर|भूत|भुत|horror|ghost|haunt|scary|spooky|creepy|paranormal|"
    r"daini|ডাইনি|डायन|tantri|তান্ত্রিক|तांत्रिक|pret|প্রেত|प्रेत|atma|আত্মা|आत्मा|pishach|পিশাচ|पिशाच|"
    r"shakchunni|শাঁকচুন্নি|petni|পেত্নী|brahmo|ব্রহ্মদৈত্য|nishi|নিশি|amavas|অমাবস্যা|अमावस|smashan|শ্মশান|"
    r"श्मशान|রহস্য|rohosyo|rahasya|रहस्य|mystery|thriller|golpo|গল্প|kahani|कहानी|story|stories|অলৌকিক|"
    r"alaukik|अलौकिक|chudail|चुड़ैल|কালো জাদু|kala jadu|काला जादू|tarana|তারানাথ|ভৈরব|bhairab", re.I)


def horror_only(words):
    """v86: only words that belong to ghost stories ('belly gurgles', 'feet soles girl' brought the wrong people)"""
    return [w for w in (words or []) if HORROR_WORD_RE.search(str(w))]


RETENTION_RULE = (
    "\nKEEP THEM TILL THE END (our numbers: most viewers leave in the first minute):\n"
    "- The first lines already carry unease (a sound, a smell, a wrong small thing) - no greeting, no 'today I will "
    "tell you', no long description of the weather. But UNEASE, not horror: the ghost is NOT seen or heard clearly "
    "in the first third of the story.\n"
    "- Within the first two minutes the listener must have one burning question (who / what / why) that is answered "
    "only at the very end.\n"
    "- Something small and new is noticed every 2-3 minutes (v103: a growing pile of small wrong details, not a "
    "string of loud shocks); the first real fright comes at about one third of the story.\n"
    "- Every chapter ends on a small hook that pulls into the next one. Never stop the story to talk to the "
    "listeners, never ask them to comment, like or vote.\n"
    "REAL SUSPENSE (v91 - make it truly frightening, like the best Bengali radio horror):\n"
    "- Dread before the scare: let the listener feel something is wrong long before it shows (a smell, a wet "
    "footprint, a voice saying a name nobody told it, a clock that stopped at the same minute). The unseen is "
    "scarier than the seen - show the ghost late and only in pieces.\n"
    "- Plant and pay off: every strange detail planted early returns later with a terrible meaning; nothing is left "
    "unexplained, nothing appears only to be forgotten.\n"
    "- Misdirection: the listener should suspect the wrong person or the wrong reason until the twist, and the twist "
    "must be fair - the clues were there.\n"
    "- A ticking clock or a rule (before the moon sets / never answer if it calls three times) that the characters "
    "must race against or break.\n"
    "- The ghost speaks little: short, slow, broken sentences, often the victim's own name or words the dead person "
    "used to say; a slow sinister laugh <evil laugh> may open or close at most two of the ghost's lines in the whole "
    "story. Never a funny or talkative ghost.\n"
    "- Every line follows from the line before it; nobody repeats what was just said; no sentence, event or "
    "description is ever told twice.\n")


def _hist_safe():
    try:
        with open(os.path.join(HERE, "history.json"), encoding="utf-8") as f:
            h = json.load(f)
        return h if isinstance(h, list) else []
    except Exception:
        return []


KHATA_HOLD = {}


def pick_language(history):
    """One language per page/channel (default Bengali) - a mixed-language channel splits its audience.
    Set the secret CHANNEL_LANG to "hi" for Hindi; "both" brings back one Hindi, one Bengali."""
    forced = env("LANGUAGE").lower()
    if forced in LANGS:
        return forced
    chan = (env("CHANNEL_LANG") or "bn").lower()
    if chan in LANGS:
        return chan
    last = history[-1].get("lang", "hi") if history else "bn"
    return "bn" if last == "hi" else "hi"


FORMATS = [
    "classic third-person radio-drama narration",
    "told in first person by someone who lived through it ('that night I...'), as if sharing a true experience",
    "a listener's letter read out by the narrator, then the events play out",
    "two friends telling ghost stories at night, and one story becomes real",
]


NEXT_PART = os.path.join(HERE, "next_part.json")


def load_next_part(ready_only=True, slot_hour=None):
    """Part 1 of a series saves what part 2 needs. The next part comes the NEXT DAY (part 1 today, part 2
    tomorrow, part 3 the day after), so viewers wait for it. ready_only=False: also a part not due yet."""
    try:
        with open(NEXT_PART, encoding="utf-8") as f:
            nxt = json.load(f)
        made = dt.datetime.fromisoformat(nxt["created"])
        if ready_only and slot_hour is not None and len(TRIGGERS) > 1 and \
                {21: EVENING}.get(nxt.get("slot"), nxt.get("slot")) not in (None, slot_hour):
            return None                              # the next part comes at the SAME time as part 1
        if (dt.datetime.now(dt.timezone.utc) - made).total_seconds() < 5 * 86400:
            if ready_only and env("SERIES_NEXT_DAY") != "0" and \
                    made.astimezone(extras.IST).date() >= dt.datetime.now(extras.IST).date():
                return None
            return nxt
    except Exception:
        pass
    return None


BHAIRAB = [
    {"name": "Bhairab Thakur", "gender": "male", "age": "old", "kind": "human",
     "look": "a tall thin old Bengali tantrik of about seventy, long grey matted hair tied on top of his head, thick "
             "grey beard, sharp kind eyes lined with kohl, red tilak on forehead, deep red dhoti and a black shawl, "
             "rudraksha beads, carries an old brass lantern and a bamboo staff"},
    {"name": "Paltu", "gender": "male", "age": "young", "kind": "human",
     "look": "a chubby nervous young Bengali man of about twenty-two, round face, messy short black hair, big round "
             "glasses, yellow checked shirt and blue jeans, cloth sling bag, always holding a small torch"},
]
BHAIRAB_RULE = ("RECURRING CHARACTERS: this is a case of our own ghost-hunter duo - BHAIRAB THAKUR (old tantrik, calm, "
                "wise, a little dry humour, never afraid, solves the mystery with knowledge and courage, never with "
                "black magic or harm) and his assistant PALTU (young, scared of everything, very funny, but brave "
                "when it matters). People call Bhairab Thakur for help with a haunting; they investigate, face the "
                "ghost, and Bhairab frees the troubled spirit (give the ghost a sad reason for haunting). Include both "
                "with exactly these looks: {looks}. Start with Paltu's funny line and end with a hint of the next case.")


# Taranath Tantrik - the old tantrik of Bibhutibhushan Bandyopadhyay's 1940s stories (that original is public
# domain in India). We only use the character and his world; every case is a NEW story of our own (never retell
# later books or the web series).
TARANATH = [
    {"name": "Taranath", "gender": "male", "age": "old", "kind": "human",
     "look": "a lean dark-skinned Bengali man of about sixty-five, once a wandering tantrik, now a poor astrologer: "
             "half-grey hair, short grey beard, deep piercing eyes, a faded vermilion mark on the forehead, one old "
             "rudraksha mala, a worn white dhoti and an old brown shawl, sitting by a hurricane lamp in a damp room"},
    {"name": "Kishori", "gender": "male", "age": "young", "kind": "human",
     "look": "a curious young Bengali man of about twenty-five in a white kurta and dhoti, neat side-parted black "
             "hair, thin moustache, sitting cross-legged and listening with wide eyes, 1940s Kolkata"},
]
TARANATH_RULE = (
    "TARANATH TANTRIK - in the spirit of Bibhutibhushan Bandyopadhyay's Taranath (the classic Bengali radio-drama "
    "favourite). Write a NEW story of our own - never retell or copy any published Taranath story or any radio "
    "script; use only the classic FORM below.\n"
    "THE FRAME (the present, 1940s Kolkata): KISHORI, a young man, and his friend visit old TARANATH in his "
    "damp, poor little house in a north Kolkata lane on a rainy evening - load-shedding, a hurricane lamp, rain on "
    "the tin shade, tea in chipped cups. Taranath once wandered as a tantrik; now he is a poor astrologer who has "
    "left that life and does not boast. At first he does not want to talk; a remark, an old object or the rain "
    "brings back a memory, and he begins: 'সে অনেক দিন আগের কথা...'. Kishori introduces the frame in a few calm "
    "lines (he is the narrator of the frame).\n"
    "THE TALE (the past, young Taranath's wandering years in the villages, cremation grounds, rivers and forests "
    "of Birbhum and rural Bengal, 1910s-1930s): Taranath tells it in FIRST PERSON, and the people of the tale speak "
    "in their own voices as he remembers them - a lonely village, a strange sadhak or a mysterious woman sadhika, a "
    "cremation ground at night, an old temple, a forbidden ritual someone else performs. The fear grows slowly, in "
    "real everyday detail (hunger, the long walk, a borrowed lantern, a village that will not speak); the "
    "supernatural is awesome and terrible, never cheap; Taranath is brave but honest about his fear and his "
    "mistakes; something in the end is NOT fully explained - it stays in the mind.\n"
    "Kishori interrupts only 2-3 times at tense moments with a hushed question; the tale goes back to the frame at "
    "the end: the rain has stopped or the lamp burns low, Taranath falls silent, and the friends walk home through "
    "the dark wet lanes carrying one small unexplained detail with them.\n"
    "No real mantra or ritual steps, no gore, no harm to children. Use exactly these looks: {looks}.")


# ----------------------------------------------------------------- Taranath special: Madhusundari Devi
# Bibhutibhushan Bandyopadhyay (died 1950 - public domain) wrote Taranath's second story, "মধুসুন্দরী দেবীর
# আবির্ভাব": the yogini Madhusundari. We retell THAT story (only Bibhutibhushan's, never Taradas's later books) in
# our own words as a 2-part Taranath special.
MADHU_CAST = [
    {"name": "Madhusundari", "name_local": "মধুসুন্দরী", "gender": "female", "age": "young", "kind": "ghost",
     "look": "Madhusundari Devi, a yogini (not a human being) in the form of a breathtakingly beautiful young woman "
             "of about twenty: fair glowing skin, very large calm dark eyes that seem to know everything, long open "
             "black hair to the waist, an unfamiliar ancient-looking dress unlike any Bengali saree (deep red and "
             "black cloth with old heavy gold ornaments), bare feet that make no sound, a faint silver mist around "
             "her; her presence always brings a strong musky fragrance"},
    {"name": "Sadhu", "name_local": "সাধুবাবা", "gender": "male", "age": "old", "kind": "human",
     "look": "a very tall, very dark-skinned old sadhu with long matted grey hair tied on top, a long grey beard, "
             "bloodshot calm eyes, ash on his body, a red loincloth and a rudraksha mala, sitting on a seat of five "
             "skulls under a huge chhatim tree beside a ruined temple in a sal forest"},
    {"name": "Matu Pagli", "name_local": "মাতু পাগলি", "gender": "female", "age": "old", "kind": "human",
     "look": "Matu Pagli, a wild-eyed cremation-ground madwoman of about fifty, thin and dark, tangled grey-black "
             "hair, a torn dirty red saree, iron and conch bangles, a cracked laugh, who knows far more than she says"},
    {"name": "Santhal woman", "name_local": "সাঁওতাল মেয়েটি", "gender": "female", "age": "adult", "kind": "human",
     "look": "a poor Santhal village woman of about thirty, dark skin, hair in a bun with a red flower, a simple "
             "white-and-red saree worn Santhal style, silver anklets, desperate tearful eyes"},
]
MADHU_RULE = (
    "TODAY'S TARANATH SPECIAL - 'মধুসুন্দরী দেবীর আবির্ভাব': retell Bibhutibhushan Bandyopadhyay's own (public "
    "domain) Taranath story of the yogini MADHUSUNDARI DEVI in OUR OWN WORDS (never copy his sentences; do not use "
    "anything from later Taranath books by other writers). Keep the classic frame: Kishori and his friend in "
    "Taranath's damp Kolkata room on a rainy evening; Taranath, unwilling at first, remembers.\n"
    "THE STORY, in this order (a 2-part series; never jump ahead):\n"
    "PART 1: young Taranath's wandering years in Birbhum; MATU PAGLI at a cremation ground, whose strange power "
    "first shakes him; then a ruined temple in a lonely sal forest near the BARAKAR river and a tall dark SADHU who "
    "sits under a chhatim tree on a seat of five skulls - Taranath stays and serves him. At night he sees a "
    "dazzlingly beautiful young woman in strange, foreign-looking ancient clothes talking with the sadhu, and a "
    "heavy musky fragrance fills the forest; hiding in the trees he feels she KNOWS he is watching. One night he "
    "dares to sit on the sadhu's seat himself - and suddenly she is sitting right beside him. He faints, burns "
    "with fever for days, the sadhu nurses him. The sadhu tells him the truth: she is not a woman at all but a "
    "YOGINI, MADHUSUNDARI DEVI; he teaches him how to call her (never say any real mantra or ritual step - only "
    "that he was taught) and warns him gravely: worship her as a mother or sister, NEVER desire her as a lover. "
    "Taranath leaves and begins the sadhana alone at a lonely place by the river; months of fear and failure; "
    "then one night the musk comes back... CLIFFHANGER: she appears before him.\n"
    "PART 2: for three months she comes every night - Taranath is enchanted, proud, and slowly losing his balance "
    "(he can tell people's fortunes uncannily; the villagers fear him). A poor SANTHAL WOMAN comes weeping for an "
    "amulet to save her sick children; Madhusundari's beauty turns terrifying - jealous, cold fury, she threatens "
    "to kill the woman. Taranath understands he has been playing with a venomous snake: she is a power, not a "
    "person. The climax: he protects the Santhal woman and her children, and with the old sadhu's last warning in "
    "mind he gives up the sadhana and breaks free - at a price. Madhusundari leaves him, but not completely.\n"
    "ENDING (back in the Kolkata room): Taranath falls silent; the lamp flickers; as Kishori and his friend get "
    "up, a faint MUSKY FRAGRANCE drifts through the damp room for a moment - and Taranath does not look up. "
    "Nothing is explained.\n"
    "Madhusundari speaks rarely: few words, calm, sweet, far older than her face; when angry, quiet and icy, "
    "never shouting. Use exactly these looks: {looks}.")


# ----------------------------------------------------------------- our own series: Karna Pishachini
KARNA = [
    {"name": "Nilkantha", "gender": "male", "age": "old", "kind": "human",
     "look": "Nilkantha Acharya, a thin Bengali astrologer of about sixty, grey hair combed back, grey stubble, deep "
             "tired eyes with dark circles, a red-and-black thread and a copper ring on his left hand, a cream "
             "panjabi and white dhoti, a brown woollen shawl, small round brass-rimmed glasses"},
    {"name": "Bapi", "gender": "male", "age": "young", "kind": "human",
     "look": "Bapi, Nilkantha's nephew, a slim Bengali college student of about twenty, short messy black hair, "
             "light moustache, a checked half-sleeve shirt and grey trousers, a cloth bag, a torch in his hand"},
    {"name": "Pishachini", "gender": "female", "age": "young", "kind": "ghost",
     "look": "the Karna Pishachini, a fierce tantric yogini spirit: tall, dark-skinned, wild loose black hair down to "
             "her knees, burning red eyes, a red sindoor mark on the forehead, a black saree with a blood-red border, "
             "bone and rudraksha ornaments, silver anklets, long thin fingers; she stays in smoke and lamp-shadow, "
             "mostly only a dark shape at the left shoulder; her face is seen only for a moment"},
]
KARNA_RULE = (
    "OUR OWN SERIES 'KARNA PISHACHINI', episode {n} (an original series; never copy any existing book, film or "
    "series).\n"
    "THE TRUE BELIEF - FOLLOW IT EXACTLY (it is the base of the whole series):\n"
    "* In the tantric belief of Bengal the Karna Pishachini is NOT a common ghost. She is a fierce YOGINI - in our "
    "series one of the yoginis in the following of Ma Kali - a spirit-power who NEVER comes on her own. She comes "
    "ONLY to a sadhak who calls her by a long, hard, dangerous SADHANA (night after night of japa alone at a "
    "cremation ground, on amavasya nights, with fasting, a lamp that must not go out, and terrifying tests: she "
    "frightens and tempts him to break him; if he fails or breaks a rule, he goes mad or dies).\n"
    "* When the sadhana is complete she is BOUND to that sadhak: she sits at his LEFT shoulder unseen and whispers "
    "into his ear (karna = ear) the hidden truth of anyone in front of him - their PAST and PRESENT. She does not "
    "know the future for certain. Nobody else can see or hear her.\n"
    "* She comes when he calls her - he closes his eyes, touches his left ear, says her name under his breath - "
    "never in the middle of nowhere without reason. Her presence: a sudden cold at the left ear, the smell of "
    "burnt camphor and wet earth, anklets, the lamp flame bending.\n"
    "* Her conditions (the price of the bond): he must keep her secret, keep her rules (purity, never use her "
    "power for greed or to harm the innocent), give her offerings, and give her his loyalty; she is jealous and "
    "possessive - she wants him only for herself. If a rule is broken she turns cruel: she misleads him, hurts the "
    "people close to him, and in the end she can take his life or his mind.\n"
    "* She is a power to be respected and feared, never mocked. No real mantra, no real ritual steps - show the "
    "sadhana only as a story (the night, the fear, the tests, the cost).\n"
    "THE CHARACTERS (introduce each by name and relation the first time: 'আমার মামা, নীলকণ্ঠ আচার্য...'): "
    "NILKANTHA ACHARYA, an astrologer in a small town of Nadia in the 1980s (lanterns, radio, bicycles, the last "
    "bus), who did the sadhana of the Karna Pishachini as a young man and has been bound to her ever since. His "
    "nephew BAPI, a college student who lives with him, is the only one who knows - Bapi tells the story ('my "
    "uncle...') and asks the questions the viewers would ask.\n"
    "{origin}"
    "PLOT LIKE A MASTER: every episode is one complete, tightly plotted MYSTERY-HORROR case that feels like it "
    "really happened: someone comes to Nilkantha with a problem nobody can solve (a missing daughter, a death that "
    "looks natural, a lamp that lights itself, a stolen temple idol, a letter from a dead man...). Nilkantha CALLS "
    "the Pishachini (as above) to learn the truth; she answers in riddles and half-truths, and once misleads him "
    "out of jealousy; plant 3-4 real clues and 2-3 believable suspects early; a false lead; then a twist the "
    "listener did not see coming but that is FAIR. Every whisper has a PRICE (an offering she demands, a year of "
    "his life, the peace of someone he loves). ONE STORY LINE from first to last scene: each scene follows from "
    "the previous one; nothing happens without a reason. Before the scenes, add the JSON key \"plot_plan\": "
    "{{\"case\", \"suspects\", \"clues\", \"false_lead\", \"twist\", \"price\"}} (ENGLISH) and follow it. "
    "Also add \"episode_summary\": ENGLISH, 2 sentences.\n"
    "SERIES SO FAR (never repeat a case; keep the running thread - her growing jealousy, Bapi coming closer to "
    "danger): {past}\n"
    "Use exactly these looks: {looks}. No gore, no harm to children. End with a hook: the Pishachini whispers "
    "something chilling about the NEXT case - or about Bapi.\n")


def pick_karna(history, lang):
    """the Karna Pishachini series: the day's first video on its days (Tuesday and Friday by default)"""
    days = [int(x) for x in re.findall(r"\d", env("KARNA_DAYS") or "1,4")]
    now = dt.datetime.now(extras.IST)
    if now.weekday() not in days or env("KARNA") == "0":
        return False
    today = now.date().isoformat()
    for h in history[-6:]:
        try:
            if h.get("special") == "karna" and \
                    dt.datetime.fromisoformat(h["date"]).astimezone(extras.IST).date().isoformat() == today:
                return False
        except Exception:
            pass
    return True


def karna_rule(history, lang):
    eps = [h for h in history if h.get("special") == "karna" and h.get("lang") == lang]
    past = " | ".join(f"Ep {k + 1}: {h.get('episode_summary') or h.get('title')}" for k, h in enumerate(eps))[-2500:]
    told = any(h.get("karna_origin") for h in eps)
    origin = ("" if told else
              "THIS EPISODE ALSO TELLS HOW SHE CAME (the viewers must know it): woven into the case, Nilkantha tells "
              "Bapi - in 2-3 flashback scenes - how as a young man, against his guru's warning, he did her sadhana at "
              "the cremation ground by the Jalangi river: the amavasya nights, the lamp, the fear, her tests (voices "
              "of his dead mother calling, a woman's laughter, the lamp almost going out), the night she finally "
              "came and the conditions she set. This is how she is bound to him - she never came on her own.\n")
    return KARNA_RULE.format(n=len(eps) + 1, origin=origin, past=past or "this is the FIRST episode - also show "
                             "how the town first learns that Nilkantha 'knows everything'", looks=json.dumps(KARNA))


PROMISE_FILE = os.path.join(HERE, "assets", "next_up.json")
STATE = {}                   # this run's time slot and series (for the trailer)


def load_promise(slot_hour):
    """yesterday's video promised this story for this time slot"""
    try:
        with open(PROMISE_FILE, encoding="utf-8") as f:
            d = json.load(f)
            p = d.get(str(slot_hour)) or d.get("21")      # (older promises were saved for 9 PM)
        made = dt.datetime.fromisoformat(p["made"])
        if p.get("idea") and (dt.datetime.now(dt.timezone.utc) - made).days <= 3:
            return p
    except Exception:
        pass
    return None


def save_promise(story, slot_hour, lang, continues):
    ns = story.get("next_story") if isinstance(story.get("next_story"), dict) else {}
    try:
        data = {}
        if os.path.exists(PROMISE_FILE):
            with open(PROMISE_FILE, encoding="utf-8") as f:
                data = json.load(f)
        if slot_hour == EVENING and not continues and not tomorrow_special() and ns.get("title") and ns.get("idea"):
            up = STATE.get("upcoming")
            data[str(EVENING)] = {"title": str(ns["title"])[:60], "hook": str(ns.get("hook", ""))[:200],
                          "idea": str(ns["idea"])[:600], "lang": lang,
                          "from_idea": up[0] if up else None, "series": bool(up and up[1]),
                          "made": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")}
        else:
            data.pop(str(slot_hour), None)           # the promise is kept: remove it
        os.makedirs(os.path.dirname(PROMISE_FILE), exist_ok=True)
        with open(PROMISE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception as e:
        log("  next-story promise not saved:", str(e)[:120])


BN_MONTHS = [((4, 14), "Boishakh (বৈশাখ), hot summer"), ((5, 15), "Joishtho (জ্যৈষ্ঠ), burning summer, mango season"),
             ((6, 15), "Asharh (আষাঢ়), first monsoon rain"), ((7, 16), "Srabon (শ্রাবণ), heavy monsoon"),
             ((8, 17), "Bhadro (ভাদ্র), humid late monsoon"), ((9, 17), "Ashwin (আশ্বিন), autumn, puja season"),
             ((10, 18), "Kartik (কার্তিক), misty autumn evenings, lamps for the dead (akash prodip)"),
             ((11, 17), "Ogrohayon (অগ্রহায়ণ), early winter, harvest"), ((12, 16), "Poush (পৌষ), cold winter, fog"),
             ((1, 15), "Magh (মাঘ), deep winter"), ((2, 13), "Falgun (ফাল্গুন), spring winds"),
             ((3, 15), "Choitro (চৈত্র), dry late spring")]


def tonight():
    """what kind of night tonight is in Bengal: weekday, Bengali month and season, Amavasya / Purnima"""
    now = dt.datetime.now(extras.IST)
    md = (now.month, now.day)
    order = sorted(BN_MONTHS)                        # by calendar date
    month = next((name for (start, name) in reversed(order) if md >= start), order[-1][1])
    late = now.replace(hour=23, minute=59, second=0, microsecond=0)
    moon = ""
    try:
        if extras.is_amavasya_night(late):
            moon = "AMAVASYA - the new-moon night, the darkest night of the month"
        else:
            # Purnima night = the night before the exact full moon (the tithi ends at the full moon):
            # the full moon falls between 6 PM today and 6 PM tomorrow (India time)
            import ephem
            eve = now.replace(hour=18, minute=0, second=0, microsecond=0).astimezone(dt.timezone.utc)
            full = ephem.next_full_moon(eve.strftime("%Y/%m/%d %H:%M:%S")).datetime().replace(tzinfo=dt.timezone.utc)
            if full - eve <= dt.timedelta(hours=24):
                moon = "PURNIMA - the full-moon night"
    except Exception:
        pass
    day = now.strftime("%A")
    belief = {"Saturday": "Shonibar - in Bengal a night for Shani, tantriks and spirits",
              "Tuesday": "Mongolbar - an inauspicious night, when tantriks do their sadhana"}.get(day, day)
    return day, month, moon, belief


def tomorrow_special_today():
    """is TONIGHT's 8 PM a Karna Pishachini / classic night (then yesterday's promise waits)?"""
    today = dt.datetime.now(extras.IST).weekday()
    return (today in [int(x) for x in re.findall(r"\d", env("KARNA_DAYS") or "1,4")] and env("KARNA") != "0") or \
           (today in [int(x) for x in re.findall(r"\d", env("CLASSIC_DAYS") or "6")] and env("CLASSICS") != "0")


def tomorrow_special():
    """what tomorrow's 8 PM story is: 'karna', 'classic' or None (our own story)"""
    tomorrow = (dt.datetime.now(extras.IST) + dt.timedelta(days=1)).weekday()
    if tomorrow in [int(x) for x in re.findall(r"\d", env("KARNA_DAYS") or "1,4")] and env("KARNA") != "0":
        return "karna"
    if tomorrow in [int(x) for x in re.findall(r"\d", env("CLASSIC_DAYS") or "6")] and env("CLASSICS") != "0":
        return "classic"
    return None


def next_preview(story, history, lang, slot_hour, classic, cat="", continues=False):
    """The last words: when this story's next part comes (its category's next day) - or what comes next."""
    if continues and cat:
        d, sl = next_time_of(cat, slot_hour)
        w = when_words(lang, sl, d)
        return (f"এই গল্পের পরের পর্ব আসবে {w}... তার আগে পেজটা ফলো করে রাখুন, যাতে মিস না হয়।" if lang == "bn" else
                f"इस कहानी का अगला भाग आएगा {w}... तब तक पेज फ़ॉलो कर लीजिए, ताकि छूट न जाए।")
    d, sl, ncat = next_slot_of(slot_hour)
    w = when_words(lang, sl, d)
    pending = extras.series_get(NEXT_PART, ncat, ready_only=False)
    name = HORROR_CATS[ncat][lang]
    if pending and pending.get("title"):
        return (f"আর {w}... {name}: '{pending['title']}'-এর পরের পর্ব। অবশ্যই আসবেন।" if lang == "bn" else
                f"और {w}... {name}: '{pending['title']}' का अगला भाग। ज़रूर आइए।")
    return (f"আর {w}... {name}। আরও গভীর, আরও অন্ধকার এক গল্প। অবশ্যই আসবেন।" if lang == "bn" else
            f"और {w}... {name}। और गहरी, और अँधेरी एक कहानी। ज़रूर आइए।")


IDEAS_FILE = os.path.join(HERE, "assets", "ideas.json")


def next_idea(history, also_used=()):
    """an idea from assets/ideas.json (e.g. from Meta's suggestions) that has not been used yet: (idea, series)"""
    try:
        with open(IDEAS_FILE, encoding="utf-8") as f:
            ideas = json.load(f).get("ideas") or []
    except Exception:
        return None
    used = ({str(h.get("theme", "")).strip() for h in history} | {str(h.get("idea_used", "")).strip() for h in history}
            | {str(x).strip() for x in also_used if x})
    for it in ideas:
        idea = str((it or {}).get("idea", "")).strip()
        if idea and idea not in used:
            return idea, bool(it.get("series"))
    return None


def pick_theme(history):
    used = [h.get("theme") for h in history[-12:]]
    options = [t for t in THEMES if t not in used] or THEMES
    return random.choice(options)


# ----------------------------------------------------------------- 1. story (Gemini)
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


LORE_DIR = os.path.join(HERE, "assets", "lore")


def plan_text(plan, limit=14000):
    """The plan as JSON text that is ALWAYS complete. (11 Nov 2026: it was simply cut off after 12,000 letters -
    a long plan then was no valid JSON any more, the chapters never got their beats, and the story was written
    'without a plan': no clear beginning, no Sunday-Suspense build-up.) Too long -> its long texts are shortened."""
    def cut(v, n):
        if isinstance(v, str):
            return v[:n]
        if isinstance(v, list):
            return [cut(x, n) for x in v]
        if isinstance(v, dict):
            return {k: cut(x, n) for k, x in v.items()}
        return v
    s, n = json.dumps(plan, ensure_ascii=False), 700
    while len(s) > limit and n > 90:
        n = int(n * 0.8)
        s = json.dumps(cut(plan, n), ensure_ascii=False)
    return s


def plan_load(text):
    """the plan back from its text - also from an older one that was cut off in the middle (its complete beats)"""
    text = str(text or "").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except Exception:
        pass
    pos = len(text)
    for _ in range(60):                               # back to the end of the last complete beat
        pos = text.rfind("}", 0, pos)
        if pos < 0:
            break
        for tail in ("]}", "}", "]}}"):
            try:
                j = json.loads(text[:pos + 1] + tail)
                if isinstance(j, dict):
                    return j
            except Exception:
                continue
    return {}


# owner 29 Nov 2026: "no story may be of the same kind as another". Every story used to be planned in ONE fixed
# 14-step shape (arrival - a local's warning - false lead - midpoint - twist), so different stories still felt alike.
# Now each story gets one of EIGHT different plot shapes (the least used lately - fresh_brief picks it); step 1 (the
# hook in the first seconds) and step 14 (the last line) stay in all of them.
STORY_SHAPES = {
    "classic": """THE SHAPE (the classic Bengali radio-thriller plot, as in the great Sunday-evening suspense plays - the SHAPE
only, never their stories, names or lines):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 THE STORYTELLER'S DOOR - the story's own way in (the FRESH BRIEF's opening device): when, where, who and why.
 3 ARRIVAL - who comes where, when and WHY (a believable reason: a job, a transfer, an inheritance, a wedding,
   a shortcut, a holiday); the 3-4 people, how they are related, a little warmth and a little friction.
 4 THE FIRST WRONG NOTE - one small, specific strange detail; someone explains it away.
 5 THE WARNING - a local (old servant, caretaker, villager, priest) warns or tells the rule of the place
   ('never answer if someone calls your name three times after midnight'); the hero half-ignores it.
 6 FIRST FRIGHT - the rule is broken or the sign comes back, closer and personal; the first real fear.
 7 THE SEARCH - they look for an explanation (a locked room, an old register, a photograph, a grave); a human,
   rational explanation is believed for a while (the false lead).
 8 MIDPOINT REVEAL - a piece of the past comes out IN DIALOGUE (a death, an injustice, a broken promise); it
   changes how we see the ghost.
 9 THE GHOST COMES CLOSER - it turns on someone close (a voice of the dead mother, a companion who vanishes or
   changes); they are cut off (power cut, storm, last train gone, door locked from outside).
10 ALL IS LOST - the night of the climax; the false lead collapses; there is no way out.
11 FACE TO FACE - the confrontation, told slowly, sound by sound, line by line.
12 THE TWIST - the truth everyone missed; it was PLANTED earlier (a clue from steps 4-8) - fair, never random.
13 RESOLUTION - calm, in dialogue: what really happened, why, and what became of EVERY person.
14 THE LAST LINE - one quiet, chilling line from the narrator that keeps the listener awake.""",
    "investigation": """THE SHAPE (an investigation: someone pieces the haunting together like a case):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 THE CASE - a report, a missing person or a strange death reaches the investigator (doctor, police officer,
   journalist, insurance clerk, school teacher...): when, where, why him.
 3 ON THE SPOT - he and one companion arrive; the 3-4 people involved, each with something to hide.
 4 TESTIMONY - two accounts of the same night that do not match; one tiny detail nobody can explain.
 5 THE PLACE SPEAKS - he examines the place himself and finds a physical clue that should not exist.
 6 HE FEELS IT HIMSELF - the first real fright happens to the investigator, not to a witness.
 7 THE LIVING SUSPECT - a rational theory with a living culprit is believed (the false lead).
 8 THE RECORD - an old register / letter / photograph / court file brings out the past injustice IN DIALOGUE.
 9 SECOND INCIDENT - a witness vanishes, changes or dies; the investigator is cut off.
10 THE THEORY COLLAPSES - the living suspect is proved innocent; nothing explains it any more.
11 THE NIGHT WATCH - he waits for it where it happened; face to face, sound by sound.
12 THE SOLUTION - the truth from a clue PLANTED in steps 4-8 (fair, never random).
13 THE REPORT - calm: what really happened, why, and what became of every person.
14 THE LAST LINE - one quiet, chilling line that keeps the listener awake.""",
    "survival": """THE SHAPE (one night of survival - real time, the dawn is the goal):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 STRANDED - a believable reason they are stuck for one night (the last train gone, a flood, a broken car, a
   curfew, a closed ferry): when, where.
 3 THE GROUP - 3-5 people, how they know each other, one old quarrel between two of them.
 4 THE FIRST SIGN - something small and wrong; someone laughs it off.
 5 WHY THEY CANNOT LEAVE - one tries to go; show exactly why it fails.
 6 THE RULE IS LEARNT BY A LOSS - they lose something (a lamp, a phone, a companion for a while) and understand
   how the thing works.
 7 THE PLAN TO LAST TILL DAWN - a clever, practical plan; for a while it works.
 8 A SECRET MAKES IT WORSE - one of them hid why the thing came; the quarrel explodes.
 9 THE BARRIER FAILS - the plan breaks; the thing is inside / among them.
10 THE LOWEST HOUR - hours to dawn, no light, someone gone; all is lost.
11 THE LAST STAND - the final confrontation, sound by sound.
12 THE TWIST - the truth everyone missed, PLANTED earlier (steps 4-8).
13 DAWN - calm: what is left, what became of every person, what the daylight shows.
14 THE LAST LINE - one quiet, chilling line that keeps the listener awake.""",
    "mind": """THE SHAPE (psychological suspense - is it a ghost or the mind?):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 ONE ORDINARY LIFE - the hero's everyday life and one wound (grief, guilt, sleeplessness, a loss), shown not told.
 3 THE CHANGE - a move, a new job, a return to an old house; the people around him.
 4 SMALL THINGS - things that could be tiredness: a misplaced object, a voice in the next room.
 5 THE DOUBTERS - family / a doctor gently say it is his mind; he half believes them.
 6 ONLY HE SEES IT - something clear and frightening that nobody else witnesses.
 7 THE TEST - he sets a test to prove it is real (a chalk line, a recorder, a locked drawer) - the test answers.
 8 WHAT HE BURIED - the past he hid from everyone comes out IN DIALOGUE.
 9 THE ONE HE LOVES - someone close is in danger - from the thing, or from him?
10 NOBODY BELIEVES - he is alone; all is lost.
11 FACE TO FACE - with the thing and with himself.
12 THE TWIST - which part was real, from clues PLANTED in steps 4-8 (fair).
13 RESOLUTION - calm: what really happened and what became of every person (one small question may stay).
14 THE LAST LINE - one quiet, chilling line that keeps the listener awake.""",
    "frame": """THE SHAPE (a tale within a tale - a stranger tells it, and the tale reaches the listener):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 THE MEETING - the narrator meets a stranger (a night train, a tea stall in the rain, a hospital bench) who
   offers to tell what happened to him.
 3 THE INNER STORY BEGINS - its place, its people, why they were there.
 4 THE FIRST WRONG NOTE - in the inner story; the narrator interrupts once with a question.
 5 THE WARNING - in the inner story.
 6 FIRST FRIGHT - in the inner story; back in the frame something small echoes it (the lamp flickers).
 7 THE SEARCH - and a false explanation.
 8 THE PAST COMES OUT - in dialogue.
 9 IT COMES CLOSER - someone is cut off; the stranger's voice changes as he tells it.
10 ALL IS LOST - in the inner story.
11 THE INNER CLIMAX - face to face, sound by sound.
12 THE TWIST - back in the frame: the truth links the stranger and the narrator (PLANTED earlier).
13 RESOLUTION - calm: what became of everyone, inside and outside the tale.
14 THE LAST LINE - one quiet, chilling line that keeps the listener awake.""",
    "legend": """THE SHAPE (a village legend - the old rule and its price):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 THE LEGEND - the village, its old rule and the story everyone half believes, told the way elders tell it.
 3 THE ONE WHO DOES NOT BELIEVE - who he is, why he came back / came, his family.
 4 THE NIGHT THE RULE MATTERS - a festival, a full moon, a wedding, a harvest.
 5 THE ELDER'S WARNING - specific, strange, practical.
 6 THE RULE IS BROKEN - by pride, love or need - shown, with its reason.
 7 SMALL CONSEQUENCES - the cattle, the well, a child's dream.
 8 THE ORIGIN - why the rule exists: an old injustice, told IN DIALOGUE.
 9 IT TAKES SOMETHING PRECIOUS - a person, a voice, a face.
10 THE PRICE - what the spirit wants back; all is lost.
11 THE OLD RITE - the hero must face it the old way, sound by sound.
12 THE TWIST - the truth about the legend, PLANTED earlier (steps 4-8).
13 THE VILLAGE AFTER - calm: what became of every person and of the rule.
14 THE LAST LINE - one quiet, chilling line that keeps the listener awake.""",
    "object": """THE SHAPE (a cursed object - it passes from hand to hand):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 THE OBJECT - found, bought cheap, inherited or gifted: what it is, exactly, and where it came from.
 3 THE FAMILY - the people of the house and their small hopes.
 4 THE FIRST WRONG NOTE - around the object, small and specific.
 5 SOMEONE RECOGNISES IT - an old dealer / priest / grandmother knows what it is and what it does.
 6 THE FIRST PRICE - a small loss that follows the object's 'gift'.
 7 GETTING RID OF IT - they sell / throw / burn it - and it comes back (show how).
 8 ITS ORIGIN - who made it and why, told IN DIALOGUE (the promise or wrong inside it).
 9 IT CHOOSES THE CLOSEST ONE - the person the hero loves most.
10 NO WAY OUT - every escape tried; all is lost.
11 UNDOING IT - the hero faces what lives in it, sound by sound.
12 THE TWIST - the object's real rule, PLANTED earlier (steps 4-8).
13 RESOLUTION - calm: what became of every person and of the object.
14 THE LAST LINE - one quiet, chilling line that keeps the listener awake.""",
    "witness": """THE SHAPE (witnesses - one night told by the people who were there):
 1 HOOK - the most frightening sound or line from later in the story, heard for a moment, not explained.
 2 THE INCIDENT - the narrator (a reporter, a grandson, a new officer) tells what is known: the date, the place,
   what was found the next morning.
 3 THE FIRST WITNESS - his account, in his own voice and manner.
 4 THE SECOND WITNESS - her account does not match his; one detail stands out.
 5 THE PLACE TODAY - the narrator goes there; what is still there.
 6 THE FIRST FRIGHT - it happens to the narrator himself.
 7 THE THIRD WITNESS - the one who was really there that night agrees to speak.
 8 THAT NIGHT - his story begins, told forward, scene by scene, in dialogue.
 9 IT CAME CLOSER - that night: who was cut off, how.
10 ALL WAS LOST - that night.
11 FACE TO FACE - that night, sound by sound.
12 THE TWIST - one witness is not who he seemed - PLANTED earlier (steps 3-8).
13 RESOLUTION - calm: what became of every person, then and now.
14 THE LAST LINE - one quiet, chilling line that keeps the listener awake.""",
}


def shape_of(key):
    """the plot shape text for the planner and the 14 step names for the script doctor"""
    text = STORY_SHAPES.get(key) or STORY_SHAPES["classic"]
    names = [m.group(1).strip().lower() for m in re.finditer(r"^\s*\d+\s+([A-Z][A-Z' -]+?)\s+-", text, re.M)]
    return text, ", ".join(names[:14])


def plan_story(lang, theme, extra_rules, fmt, parts=1):
    """A professional writers' room BEFORE the script: (1) plan the whole plot as a chain of cause and effect,
    every decision and its consequence, the escalating scares, clues and twist; (2) a 'script doctor' finds the
    plot holes and unrealistic choices and returns the corrected plan. The script then follows it beat by beat."""
    if MOCK or env("PLAN") == "0" or not env("GEMINI_API_KEY"):
        return ""
    key = env("GEMINI_API_KEY")
    shape_key = (STATE.get("fresh") or {}).get("shape") or "classic"
    shape_text, shape_names = shape_of(shape_key)
    log(f"  story shape: {shape_key}")
    ask1 = f"""You are the head writer of India's best horror audio-drama series. Plan (do not write yet) ONE
long, realistic, truly frightening {LANGS[lang]['name']} horror story. Idea: {theme}. Telling style: {fmt}.
Rules and material to use:
{extra_rules[-9000:]}

Return ONLY JSON (ENGLISH):
{{"premise": "2 sentences",
 "when_where": "month, weekday, time of day it begins; the exact town/village and place",
 "characters": [{{"name": "", "gender": "male/female", "age": "", "kind": "human/ghost", "who": "relation/job/home", "wants": "", "fears": "", "secret": "ONLY for the one person whose secret is the twist; '' for everybody else"}}],
 "beats": [{{"n": 1, "step": 1, "what_happens": "", "because": "what in the previous beat causes this one", "decision": "who decides what, and WHY (or '')", "follow_up": "how and in which beat this decision is carried out or why it fails - shown, not skipped", "new_fear": "the new, fresh frightening detail of this beat (never a stock phrase)"}}],
 "clues": ["clue - beat where planted - beat where it pays off"],
 "twist": "", "resolution": "what really happened, why, and what became of every character", "last_line": ""}}
Make {max(14, int(16 * parts))} beats{f" for a story told in {parts} parts of about {int(LONG_MIN)} minutes each (add the key part to every beat: 1 or 2...; part 1 = steps 1-9 and ends on a big cliffhanger, the last part = steps 9-14 and solves everything)" if parts > 1 else ""} that follow THE SHAPE below EXACTLY, step by step (if THE OWNER'S MODEL STORIES above give steps, blend them: THIS
shape decides what KIND of plot it is, the model story decides the pacing, the shares of the length and the way of telling),
in this order (a step may take 2 beats; add the key "step": 1-14 to every beat, and "because": what in the
previous beat causes this one).
{shape_text}
THE FEAR LADDER: every beat is more frightening than the one before (only one short calm moment, just before
step 9, to make the next fall harder). Every scare is NEW, specific and sensory - never a stock phrase.
THE CLASSIC BENGALI RADIO-THRILLER SHAPE (the style of the great Kolkata radio suspense plays - style only):
- a SMALL cast (3-5 people, each with a clear voice: age, temper, way of speaking) and ONE main place;
- ACT 1 (first quarter): a calm, real, ordinary situation; the people and why they are there; the first small
  wrong note that nobody can explain;
- ACT 2 (middle half): the dread grows step by step - every beat is a scene of real conversation in which
  something new is noticed, argued about, tested; the midpoint reveals a piece of the past; a false
  explanation is believed for a while;
- ACT 3 (last quarter): the night of the climax, the truth comes out in dialogue (a confession, a letter, an
  old servant who finally speaks), the twist, and a calm explanation of everything - then ONE last chilling line;
- every beat follows from the one before (cause -> effect); nothing important happens off-stage; no beat
  repeats an earlier scare; the listener can always follow who is where and why;
- TIME ONLY MOVES FORWARD, beat after beat: never 'a month later' in the middle and then back to the same
  night; no flash-forwards; the past appears ONLY when a character tells it or reads it (clearly as a memory).
  A big time jump is allowed only once, at the very end (an epilogue), with a clear spoken bridge."""
    ask2 = """You are a strict script doctor. Here is a horror story plan as JSON. FIRST check THE SHAPE: the
beats must follow the 14 steps of THIS story's shape in order (""" + shape_names + """) - add any missing
step, move any step that is out of order. Every beat must be CAUSED by the beat
before it ("because"); the fear must rise beat by beat; the twist's clue must be planted in steps 4-8.
Then find EVERY other problem: a decision
that is not followed up (someone decides to leave - why couldn't he? show it), a person acting unrealistically,
a coincidence, an unexplained event, a jump in time or place without a bridge, a clue with no payoff, a scare
that repeats an earlier one, a weak or unfair twist, an unclear ending, anything that breaks the belief/facts.
Fix all of them. Return ONLY the corrected plan as JSON with the same keys plus "fixed": ["each problem and fix"].
PLAN:
"""
    plan = None
    # the plan is too important to skip: the best models first, then (after a wait) EVERY model, the light ones
    # too - without a plan the chapters cannot be given their own beats and the story falls apart
    for model in (gemini_models(key)[:3] + ["WAIT"] + gemini_models(key)):
        if model == "WAIT":
            if plan:
                break
            log("  story plan: Gemini busy - waiting 90 s and trying again (a story without a plan falls apart)")
            time.sleep(90)
            continue
        try:
            body = {"contents": [{"parts": [{"text": ask1}]}],
                    "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"}}
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=240)
            if not r.ok:
                log(f"  story plan: {model} {r.status_code}")
                continue
            plan = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            if not plan.get("beats"):
                plan = None
                continue
            body["contents"][0]["parts"][0]["text"] = ask2 + json.dumps(plan, ensure_ascii=False)
            body["generationConfig"]["temperature"] = 0.5
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=240)
            if r.ok:
                p2 = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                if p2.get("beats") and len(p2["beats"]) >= len(plan["beats"]) * 0.8:
                    log(f"  script doctor fixed {len(p2.get('fixed') or [])} problem(s) in the plan")
                    plan = p2
            break
        except Exception as e:
            log(f"  story plan ({model}) failed: {str(e)[:120]}")
    if not plan:
        return ""
    log(f"Story plan ready: {len(plan['beats'])} beats - {str(plan.get('premise', ''))[:120]}")
    plan.pop("fixed", None)
    return plan_text(plan)


def find_source_story(theme, history):
    """Search the internet for ONE big, really frightening horror story to build today's story on - a folk legend,
    an urban legend, a famous haunted-place story, a reported 'true' experience or a public-domain story (never a
    copyrighted modern book / film / series). Returns (source name, full plot + facts) or ("", "")."""
    if MOCK or env("SOURCE_STORY") == "0" or not env("GEMINI_API_KEY"):
        return "", ""
    key = env("GEMINI_API_KEY")
    used = [h.get("source") for h in history if h.get("source")][-60:]
    prompt = f"""Search the internet, then answer. We make Bengali horror audio-story videos. Find ONE big, truly
terrifying, well-loved horror story that fits this idea: {theme}
It must be a folk legend, an urban legend, a famous haunted-place story (India / Bengal first, else the world), a
widely reported 'true' ghost experience, or a public-domain story (author died more than 60 years ago). NOT the
plot of a copyrighted modern book, film or web series. Not one of these (already used): {json.dumps(used)}

Answer in English:
SOURCE: <the story's name> - <where it comes from>
PEOPLE: every person: name, who they are, where they come from
FULL STORY (600-900 words), in time order: how it began (when, who, where from, why and how they came to the
place), every event in order as the fear grows, the climax, the ending and what really happened.
FACTS: what the tradition says about this ghost / spirit / belief (its form, how it comes, its rules)."""
    for model in gemini_models(key)[:3]:
        for tools in ([{"google_search": {}}], None):
            body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.7}}
            if tools:
                body["tools"] = tools
            try:
                r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                                  json=body, timeout=200)
                if r.status_code == 400 and tools:
                    continue
                if not r.ok:
                    log(f"  source story: {model} {r.status_code}")
                    break
                text = "\n".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]).strip()
                mm = re.search(r"SOURCE:\s*(.+)", text)
                if not mm or len(text) < 800:
                    break
                name = mm.group(1).strip()[:120]
                log(f"Source story from the internet ({model}): {name}")
                return name, text[:7000]
            except Exception as e:
                log(f"  source story ({model}) failed: {str(e)[:120]}")
                break
    return "", ""
HORROR_HOOK = """
KEEP THEM LISTENING:
- One short chilling hook line first, then the real beginning (see above) - no slow, empty description, but a
  proper introduction of the people: the listener must know who they are and care about them.
- OPEN LOOPS: every 2-3 scenes raise a new question before answering the old one. Every scene ends on a small
  cliffhanger or a strong feeling. Change the rhythm: tense short lines, a quiet moment, then a shock.
- NEVER REPEAT: no line, sentence or event is said twice; every scene shows something NEW.
- The text of a line is ONLY the spoken words - never stage directions like (long pause), [short pause], (sighs)
  in "text"; such tags go only in "voice_text" as <long pause>, <sigh>.
"""


def research_brief(subject, cache_key=None):
    """BEFORE WRITING: look the subject up on the internet (Gemini with Google Search) - the true belief, form, look,
    behaviour, how it comes, its rules; for a known story its real characters and plot. The story must follow it.
    Fixed subjects (a series, a classic) are kept in assets/lore for 60 days."""
    if MOCK or env("RESEARCH") == "0":
        return ""
    key = env("GEMINI_API_KEY")
    if not key:
        return ""
    path = os.path.join(LORE_DIR, re.sub(r"[^a-z0-9]+", "_", cache_key.lower())[:60] + ".json") if cache_key else None
    if path and os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                c = json.load(f)
            if (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(c["made"])).days <= 60 and c.get("brief"):
                log("Research brief (saved):", c["brief"][:160].replace("\n", " "), "...")
                return c["brief"]
        except Exception:
            pass
    prompt = f"""Search the internet first, then answer. Subject of a horror story we are going to write:
{subject}

Identify the central supernatural being / belief / ritual / place / custom of this subject (and, if it is a known
published story, the story itself). Then write a factual RESEARCH BRIEF in English (max 280 words) of what the
traditional sources and folklore REALLY say, as bullet points:
- what it is and which tradition/region it belongs to (Bengal, India...)
- its true form and look
- how it behaves; what it can and cannot do
- how it comes: what calls it, binds it or wakes it (does it ever come on its own?)
- its rules, taboos, the price, and how people protect themselves
- for a known story: the real characters' names and how they are related, the plot in order, the ending
- COMMON MISTAKES a writer must avoid about it
No mantras, no step-by-step ritual instructions. If sources disagree, give the most common Bengali belief."""
    for model in gemini_models(key)[:3]:
        for tools in ([{"google_search": {}}], None):
            body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.3}}
            if tools:
                body["tools"] = tools
            try:
                r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                                  json=body, timeout=180)
                if r.status_code == 400 and tools:
                    continue                         # this model cannot search: ask it without searching
                if not r.ok:
                    break
                parts = r.json()["candidates"][0]["content"]["parts"]
                brief = "\n".join(p.get("text", "") for p in parts).strip()[:2500]
                if len(brief) < 150:
                    break
                log(f"Research brief ({model}{', web search' if tools else ''}):", brief[:160].replace("\n", " "), "...")
                if path:
                    try:
                        os.makedirs(LORE_DIR, exist_ok=True)
                        with open(path, "w", encoding="utf-8") as f:
                            json.dump({"made": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
                                       "subject": subject, "brief": brief}, f, ensure_ascii=False, indent=1)
                    except Exception:
                        pass
                return brief
            except Exception as e:
                log(f"  research ({model}) failed: {str(e)[:120]}")
                break
    return ""


STAGE_RX = re.compile(r"\s*[\(\[\{<][^\)\]\}>]{0,40}[\)\]\}>]\s*")
PAUSE_RX = re.compile(r"\b(?:long|short|brief|dramatic)?\s*pause\b|\b(?:sighs?|gasps?|laughs?|whispers?)\b|"
                      r"(?:দীর্ঘ|লম্বা|ছোট|সংক্ষিপ্ত)\s*(?:বিরতি|বিরাম|পজ)|(?:लंबा|लम्बा|छोटा)\s*(?:विराम|ठहराव|पॉज़)", re.I)


SPELL_FIX = [   # common wrong spellings (they are also read out wrongly)
    (r"শাক(?:\s*)চু(?:ন্নি|নি|ন্নী|নী)|শাঁকচু(?:নি|নী|ন্নী)|শাঁকচুন্নী", "শাঁকচুন্নি"),
    (r"ব্রম্ভদৈত্য|ব্রহ্মদত্যি|ব্রম্মদৈত্য", "ব্রহ্মদৈত্য"), (r"পেত্নী", "পেত্নি"), (r"শশ্মান|শ্মষান", "শ্মশান"),
    (r"তান্ত্রীক", "তান্ত্রিক"), (r"স্কন্দকাটা", "স্কন্ধকাটা"),
]


SOUND_WORDS = [   # (words in the line, the sound to play exactly on that word)
    (("ঢং", "ঢঙ", "ঘণ্টা", "ঘন্টা", "टन टन", "घंटा", "घंटे की", "घंटी"), "bell"),
    (("টোকা", "ঠকঠক", "ঠক ঠক", "খটখট", "খট খট", "কড়া নাড়", "दस्तक", "खट-खट", "खटखट", "ठक-ठक"), "knocking on a wooden door"),
    (("নূপুর", "ঘুঙুর", "মল বাজ", "पायल", "घुंघरू"), "anklet bells jingling slowly"),
    (("ক্যাঁচ", "কাঁচকোঁচ", "चरमराह", "चूँ-चूँ"), "old wooden door creaks open"),
    (("চিৎকার", "আর্তনাদ", "চেঁচিয়ে", "चीख", "चिल्ला"), "terrified scream"),
    (("কুকুরের কান্না", "কুকুরটা কেঁদে", "কুকুর ডেকে", "কুকুরের ডাক", "कुत्ते रो", "कुत्ता रो", "कुत्ते भौंक"), "dog howling at night"),
    (("শেয়াল", "हुआँ", "सियार"), "jackals howling at night"),
    (("বাজ পড়", "মেঘ ডাক", "মেঘের গর্জন", "बिजली कड़", "बादल गरज"), "thunder crack"),
    (("শাঁখ", "शंख"), "conch shell blowing"),
    (("উলু", "উলুধ্বনি"), "bengali women ululation"),
    (("হুইসল", "ট্রেনের বাঁশি", "सीटी"), "train whistle"),
    (("পায়ের শব্দ", "পায়ের আওয়াজ", "পায়ের আওয়াজ", "পায়ের শব্দ", "কদমों", "कदमों की आहट", "क़दमों"), "slow footsteps on wooden floor"),
    (("ফুঁপিয়ে", "কান্নার শব্দ", "কেউ কাঁদছে", "सिसक", "रोने की आवाज़"), "woman sobbing softly"),
    (("কাচ ভাঙ", "কাঁচ ভাঙ", "शीशा टूट", "कांच टूट"), "glass shatters"),
    (("শেকল", "শিকল", "जंजीर", "ज़ंजीर"), "chains rattling"),
    (("পেঁচা", "उल्लू"), "owl hooting at night"),
    (("দড়াম", "দুম করে", "সজোরে বন্ধ", "धड़ाम", "ज़ोर से बंद"), "door slams shut"),
    (("ঝনঝন", "ঝন ঝন", "झनझन"), "metal pots falling and clattering"),
]


def bell_kind(text):
    if any(w in text for w in ("ঘড়ি", "घड़ी")):
        return "old wall clock chiming slowly"
    if any(w in text for w in ("মন্দির", "আরতি", "मंदिर", "आरती")):
        return "temple bell ringing"
    if any(w in text for w in ("গির্জা", "চার্চ", "चर्च")):
        return "church bell tolling in the distance"
    return "heavy bell tolling slowly"


def sync_sounds(story):
    """A sound that the words name is heard EXACTLY when it is said: 'ঘণ্টা বাজছে, ঢং... ঢং...' -> the bell on
    'ঢং'. Adds the missing sound effects and ties existing ones to their word (never before or after)."""
    added = tied = 0
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            text = str(ln.get("text", ""))
            sfx = [x for x in (ln.get("sfx") or []) if isinstance(x, dict) and x.get("sound")]
            n_auto = 0
            for words, sound in SOUND_WORDS:
                hit = next((w for w in words if w in text), None)
                if not hit:
                    continue
                if sound == "bell":
                    sound = bell_kind(text)
                key = set(re.findall(r"[a-z]+", sound)) - {"a", "on", "the", "at", "of", "slowly", "night", "in"}
                same = next((x for x in sfx if key & set(re.findall(r"[a-z]+", str(x["sound"]).lower()))), None)
                if same:
                    if not str(same.get("word", "")).strip() or str(same["word"]).strip(" .,!?।") not in text:
                        same["word"] = hit
                        tied += 1
                elif n_auto < 2:
                    sfx.append({"sound": sound, "word": hit})
                    n_auto += 1
                    added += 1
            ln["sfx"] = sfx
    if added or tied:
        log(f"  sounds in sync with the words: {added} added, {tied} tied to their word")


def dedupe_story(story, window=None):
    """THE SAME THING NEVER SAID TWICE: scans the entire story (plus intra-line clauses and narrator-character
    echoes) so no sentence or line is ever doubled."""
    from difflib import SequenceMatcher
    key = lambda s: re.sub(r"[^\wঀ-৿ऀ-ॿ]", "", extras.strip_tags(s))
    recent, removed = [], 0
    calls = {}
    laugh = re.compile(r"^(?:[হহিহোখি]+|[हहिहोखि]+|ha|hi)+$", re.I)
    lines = [(sc, ln) for sc in story.get("scenes") or [] for ln in sc.get("lines") or []]
    for idx, (sc, ln) in enumerate(lines):
        spk = str(ln.get("speaker", "narrator")).lower()
        nar = spk.startswith("narrat")
        neigh = [key(lines[q][1].get("text", "")) for q in (idx - 2, idx - 1, idx + 1, idx + 2)
                 if 0 <= q < len(lines) and q != idx
                 and not str(lines[q][1].get("speaker", "narrator")).lower().startswith("narrat")]
        sents = split_sentences(str(ln.get("text", "")))
        keep = []
        pool = recent if window is None else recent[-window:]
        for s in sents:
            k = key(s)
            if not k:
                continue
            if 0 < len(k) < 14 and len(sents) > 1 and not laugh.match(k):
                calls[k] = calls.get(k, 0) + 1
                if calls[k] > 2:
                    removed += 1
                    continue
            # Check against entire story history AND already-kept sentences in this same line
            in_line_dup = len(k) >= 10 and any(
                k == key(prev_s) or SequenceMatcher(None, k, key(prev_s)).ratio() >= 0.72 for prev_s in keep
            )
            dup = len(k) >= 12 and any(
                k == r or SequenceMatcher(None, k, r).ratio() >= 0.74 for r, _sp in pool
            )
            echo = nar and len(k) >= 12 and any(
                len(nk) >= 10 and (nk in k or SequenceMatcher(None, k, nk).ratio() >= 0.72) for nk in neigh
            )
            if in_line_dup or dup or echo:
                removed += 1
                continue
            keep.append(s)
            recent.append((k, spk))
            pool = recent if window is None else recent[-window:]
        if len(keep) != len(sents):
            ln["text"] = " ".join(keep)
            ln.pop("voice_text", None)
    for sc in story.get("scenes") or []:
        sc["lines"] = [ln for ln in sc.get("lines") or [] if str(ln.get("text", "")).strip()]
    story["scenes"] = [sc for sc in story.get("scenes") or [] if sc.get("lines")]
    if removed:
        log(f"  removed {removed} repeated sentence(s) (the same thing is never said twice)")


def clean_story_text(story):
    """Only the spoken words go into "text" (= subtitles + voice): stage directions like (long pause), [sighs],
    <short pause> are removed; a line that repeats an earlier one is dropped."""
    seen, removed = set(), 0
    for sc in story.get("scenes") or []:
        out = []
        for ln in sc.get("lines") or []:
            t = str(ln.get("text", ""))
            for a, b in SPELL_FIX:
                if re.search(a, t):
                    t = re.sub(a, b, t)
                    ln["text"] = t
                    if ln.get("voice_text"):
                        ln["voice_text"] = re.sub(a, b, str(ln["voice_text"]))
            t2 = STAGE_RX.sub(" ", t)
            t2 = PAUSE_RX.sub(" ", t2) if re.search(r"[ঀ-৿ऀ-ॿ]", t2) else t2
            t2 = re.sub(r"\s{2,}", " ", t2).strip(" ,")
            if t2 != t.strip():
                t2 = t2.lstrip(" ,.…।")
            for k in ("en",):
                if ln.get(k):
                    ln[k] = re.sub(r"\s{2,}", " ", STAGE_RX.sub(" ", str(ln[k]))).strip()
            key = re.sub(r"[^\wঀ-৿ऀ-ॿ]", "", t2)
            if not key or (len(key) > 12 and key in seen):
                removed += 1
                continue
            seen.add(key)
            if t2 != t:
                ln["text"] = t2
                if ln.get("voice_text"):              # keep the acting tags, but the same words
                    ln["voice_text"] = re.sub(r"\[([^\]]{1,24})\]|\(([^\)]{1,24})\)",
                                              lambda mm: f"<{mm.group(1) or mm.group(2)}>", str(ln["voice_text"]))
            out.append(ln)
        sc["lines"] = out
    story["scenes"] = [sc for sc in story.get("scenes") or [] if sc.get("lines")]
    if removed:
        log(f"  removed {removed} repeated / empty line(s)")
    try:
        dedupe_story(story)
    except Exception as e:
        log("  repeat check skipped:", str(e)[:100])
    try:                                             # v81: how real people call each other
        natural_names(story)
    except Exception as e:
        log("  name check skipped:", str(e)[:100])
    try:                                             # v81: no sentence that an earlier story already said
        drop_said_before(story)
    except Exception as e:
        log("  said-before check skipped:", str(e)[:100])


HONORIFICS = ("ডাক্তার", "ডঃ", "ডা.", "মিস্টার", "শ্রী", "শ্রীমতী", "ইন্সপেক্টর", "অফিসার", "প্রফেসর", "মাস্টার", "দারোগা",
              "डॉक्टर", "डॉ.", "मिस्टर", "श्री", "श्रीमती", "इंस्पेक्टर", "प्रोफेसर")
RELATION_TAIL = ("পিসি", "মাসি", "দিদি", "দাদা", "কাকা", "কাকু", "জেঠু", "জেঠা", "বৌদি", "মামা", "মাসিমা", "পিসিমা", "দাদু",
                 "ঠাকুমা", "দিদিমা", "ঠাকুর", "মশাই", "बुआ", "मौसी", "दीदी", "भैया", "चाचा", "मामा", "दादा", "दादी")
BN_VOWEL_END = "ািীুূৃেৈোৌঅআইঈউঊএঐওঔ"


def _bn_attach(word, suffix):
    """Bengali case endings after a name: 'অনির্বাণ' + possessive -> 'অনির্বাণের', 'মিনু' -> 'মিনুর'"""
    if suffix in ("র", "ের"):
        return word + ("র" if word[-1] in BN_VOWEL_END else "ের")
    return word + suffix


def natural_names(story):
    """(13 Nov 2026: 'অনির্বাণ চ্যাটার্জি, আমার পাশে এসে দাঁড়া!' - nobody talks like that) In what people SAY, a
    full name becomes the first name (an elder: surname + 'মশাই', a doctor/officer: title + surname); the storyteller
    keeps the full name only the first time."""
    changes = 0
    for c in story.get("characters") or []:
        if not isinstance(c, dict) or str(c.get("kind", "human")).startswith("ghost"):
            continue
        full = re.sub(r"\s+", " ", str(c.get("name_local") or "")).strip()
        ws = full.split()
        if len(ws) < 2 or ws[-1] in RELATION_TAIL or len(ws) > 4:
            continue
        title = ws[0] if ws[0] in HONORIFICS else ""
        rest = ws[1:] if title else ws
        if len(rest) < 2:
            continue
        given, surname = rest[0], rest[-1]
        old = str(c.get("age", "")).lower() in ("old",) or "old" in str(c.get("age", "")).lower()
        male = not str(c.get("gender", "male")).lower().startswith("f")
        if title:
            talk = f"{title} {surname}"
        elif old and male and re.search(r"[\u0980-\u09FF]", surname):
            talk = f"{surname}মশাই"
        else:
            talk = given
        rx = re.compile(re.escape(full) + r"(দের|ের|র|কে|ও|ই)?(?![\u0980-\u09FF\u0900-\u097F])")
        first_seen = [False]

        def sub(m, who):
            nonlocal changes
            if who == "narrator" and not first_seen[0]:
                first_seen[0] = True
                return m.group(0)
            changes += 1
            base = talk if who != "narrator" else given if not title else f"{title} {surname}"
            suf = m.group(1) or ""
            return _bn_attach(base, suf) if suf and re.search(r"[\u0980-\u09FF]", base) else base + suf
        for sc in story.get("scenes") or []:
            for ln in sc.get("lines") or []:
                who = "narrator" if str(ln.get("speaker", "narrator")).lower().startswith("narrat") else "person"
                before = first_seen[0]
                if ln.get("text") and full in str(ln["text"]):
                    ln["text"] = rx.sub(lambda m: sub(m, who), str(ln["text"]))
                after = first_seen[0]
                if ln.get("voice_text") and full in str(ln["voice_text"]):
                    first_seen[0] = before            # (the voice says exactly what the subtitle shows)
                    ln["voice_text"] = rx.sub(lambda m: sub(m, who), str(ln["voice_text"]))
                    first_seen[0] = after
    if changes:
        log(f"  names: {changes} full name(s) made natural (people call each other by first name / relation)")


SAID_FILE = os.path.join(HERE, "assets", "said_before.json")


def _sent_keys(text):
    for s in re.split(r"(?<=[।!?])\s+|\.{3}\s*", str(text)):
        k = re.sub(r"[^\u0980-\u09FF\u0900-\u097F]", "", s)
        if len(k) >= 18:
            yield s, k


def drop_said_before(story):
    """a storyteller's sentence that an EARLIER story already said word for word is taken out (a stock line that
    comes in story after story makes every story sound the same)"""
    old = set((_jload(SAID_FILE, {}) or {}).get("keys") or [])
    if not old:
        return
    cut = 0
    for sc in story.get("scenes") or []:
        keep = []
        for ln in sc.get("lines") or []:
            if not str(ln.get("speaker", "narrator")).lower().startswith("narrat"):
                keep.append(ln)
                continue
            t = str(ln.get("text", ""))
            bad = [s for s, k in _sent_keys(t) if k in old]
            for s in bad:
                t = t.replace(s, " ")
                cut += 1
            t = re.sub(r"\s{2,}", " ", t).strip()
            if bad:
                ln["text"] = t
                ln.pop("voice_text", None)
            if re.search(r"[\u0980-\u09FF\u0900-\u097F]", t):
                keep.append(ln)
        sc["lines"] = keep
    if cut:
        log(f"  {cut} sentence(s) that earlier stories already said were taken out")


def remember_said(story):
    """after a story is out: its storyteller's sentences are remembered (the last ~40 stories)"""
    d = _jload(SAID_FILE, {}) or {}
    keys = list(d.get("keys") or [])
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            if str(ln.get("speaker", "narrator")).lower().startswith("narrat"):
                keys += [k for _s, k in _sent_keys(ln.get("text", ""))]
    d["keys"] = list(dict.fromkeys(keys))[-6000:]
    _jsave(SAID_FILE, d)


CLICHES = {
    "bn": ["শিরদাঁড়া বেয়ে ঠান্ডা স্রোত", "পচা ফুলের গন্ধ", "রক্ত জল করা হাসি", "গা ছমছম করে উঠল", "হিমশীতল হাওয়া",
           "দপদপ করে নিভে গেল", "বুকের ভেতরটা ধড়াস করে উঠল", "সারা শরীরে কাঁটা দিয়ে উঠল", "পায়ের তলার মাটি সরে গেল",
           "নিঃশ্বাস আটকে এল", "কেউ যেন পেছনে দাঁড়িয়ে আছে", "চোখ দুটো জ্বলছে", "অদ্ভুত এক গন্ধ", "রক্ত হিম হয়ে গেল"],
    "hi": ["रीढ़ की हड्डी में ठंडी लहर", "सड़े फूलों की गंध", "खून जमा देने वाली हँसी", "रोंगटे खड़े हो गए", "बर्फ़ जैसी ठंडी हवा",
           "दिल धक से रह गया", "पैरों तले ज़मीन खिसक गई", "साँस अटक गई", "कोई पीछे खड़ा है", "आँखें जल रही थीं",
           "अजीब सी गंध", "खून जम गया", "सन्नाटा छा गया", "दीया टिमटिमा कर बुझ गया"],
}
CLICHE_ROOTS = {"bn": ["শিরদাঁড়া", "পচা ফুল", "রক্ত জল", "গা ছমছম", "হিমশীতল", "দপদপ", "ধড়াস", "কাঁটা দিয়ে", "রক্ত হিম",
                       "মাটি সরে"],
                "hi": ["रीढ़", "सड़े फूल", "खून जमा", "रोंगटे", "धक से", "ज़मीन खिसक", "खून जम"]}


def find_cliches(story, lang):
    """the worn-out phrases still in the story (so the editor replaces them)"""
    found = []
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            t = str(ln.get("text", ""))
            if any(r in t for r in CLICHE_ROOTS.get(lang, [])):
                found.append(t[:120])
    return found


FEMALE_WORDS = ("পিসি", "মাসি", "দিদি", "বউ", "বৌ", "মা ", "মাগো", "ঠাকুমা", "দিদিমা", "মেয়ে", "কাকিমা", "জেঠিমা",
                "বৌদি", "রানি", "দেবী", "বালা", "pishi", "mashi", "didi", "bou", "boudi", "thakuma", "didima",
                "kakima", "jethima", "rani", "devi", "bala", "girl", "woman", "aunt", "mother", "grandma", "wife",
                "mrs", "बुआ", "मौसी", "दीदी", "माँ", "दादी", "नानी", "चाची", "ताई", "भाभी", "लड़की", "औरत", "देवी",
                "bua", "mausi", "dadi", "nani", "chachi", "tai", "bhabhi")
# (11 Nov 2026) words that ALWAYS mean a woman / a female spirit - whatever gender the writer wrote. The Karna
# Pishachini, a petni, a shakchunni, a daini, a yogini ... is a WOMAN and always gets a woman's voice.
FEMALE_STRONG = ("পিশাচিনী", "পেত্নী", "পেতনি", "শাকচুন্নি", "শাঁকচুন্নি", "ডাইনি", "ডাকিনী", "যোগিনী", "ভৈরবী", "চুড়েল",
                 "সুন্দরী", "মহিলা", "নারী", "বুড়ি", "বৃদ্ধা", "কন্যা", "মেয়ে", "বউ", "বৌ", "বৌদি", "পিসি", "মাসি", "দিদি",
                 "ঠাকুমা", "দিদিমা", "কাকিমা", "জেঠিমা", "রানি", "রাণী", "দেবী", "ঠাকরুন", "গিন্নি", "মা ",
                 "pishachini", "pisachini", "pishachi", "petni", "petni", "shakchunni", "shankchunni", "daini", "dakini",
                 "yogini", "jogini", "bhairavi", "chudail", "churel", "witch", "sundari", "woman", "women", "girl", "lady",
                 "wife", "widow", "mother", "grandmother", "grandma", "daughter", "sister", "aunt", "queen", "bride",
                 "nun", "she-", "female", "mrs", "miss ", "didi", "boudi", "pishi", "mashi", "thakuma", "didima",
                 "kakima", "jethima", "rani", "devi", "thakrun", "ginni", "kanya", "nari", "mahila", "buri",
                 "पिशाचिनी", "चुड़ैल", "डायन", "योगिनी", "औरत", "लड़की", "माँ", "दादी", "नानी", "चाची", "भाभी", "दीदी",
                 "मौसी", "बुआ", "देवी", "रानी")
FEMALE_SERIES = {"karna pishachini", "the karna pishachini", "pishachini", "madhusundari", "matu pagli"}


def is_woman(c):
    """The ONE rule for a character's voice gender: the words about the person decide before the gender field."""
    name = f" {c.get('name', '')} {c.get('name_local', '')} ".lower()
    key = re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", name)).strip()
    if key in FEMALE_SERIES or key.replace("the ", "", 1) in FEMALE_SERIES or "pishachini" in key:
        return True
    if any(w in name for w in FEMALE_STRONG):
        return True
    g = str(c.get("gender", "")).lower().strip()
    if g.startswith("f") or g in ("woman", "girl", "she"):
        return True
    if any(w in name for w in MALE_WORDS):
        return False
    about = f" {c.get('look', '')} {c.get('intro_en', '')} {c.get('intro', '')} ".lower()
    she = len(re.findall(r"\b(?:she|her|hers|woman|girl|lady)\b", about))
    he = len(re.findall(r"\b(?:he|him|his|man|boy)\b", about))
    return bool(she >= 2 and she > 2 * he)


MALE_A_NAMES = {"bapi", "raja", "krishna", "ravi", "hari", "shibu", "sona", "bhola", "gora", "kana", "nanda", "rama",
                "nitai", "gopi", "kali", "bhai", "dada", "kaka", "mama", "jethu", "thakurda", "dadu", "pishemoshai",
                "ali", "babai", "tapai", "rabi", "shashi", "bishu", "montu", "pintu", "kishori", "paltu", "bapida"}
MALE_WORDS = ("দাদু", "ঠাকুরদা", "কাকা", "মামা", "জ্যাঠা", "বাবা", "খোকা", "বুড়ো", "দাদা", "মশাই", "বাবু", "ঠাকুর",
              "dadu", "kaka", "mama", "jethu", "babu", "moshai", "thakur", "khoka", "uncle", "grandfather",
              "दादा", "नाना", "चाचा", "मामा", "बाबा", "बाबू")
OLD_WORDS = ("দাদু", "ঠাকুমা", "ঠাকুরদা", "দিদিমা", "বুড়ো", "বুড়ি", "বৃদ্ধ", "বৃদ্ধা", "জ্যাঠামশাই", "dadu", "thakuma",
             "didima", "buro", "buri", "old man", "old woman", "elderly", "grandfather", "grandmother", " aged ",
             "दादा", "दादी", "नाना", "नानी", "बूढ़", "बुज़ुर्ग")
CHILD_WORDS = ("খোকা", "খুকি", "বাচ্চা", "শিশু", "ছোট্ট", "khoka", "khuki", " child", " kid", "little boy", "little girl",
               "small boy", "small girl", "baby", "बच्चा", "बच्ची", "मुन्ना", "मुन्नी")
NARRATOR_DELIVERY = ("a deep, heavy, grave, low male voice, like a man in his fifties quietly telling a true incident "
                     "late at night: natural spoken Bengali/Hindi as in real conversation, steady and a little slow; "
                     "NOT theatrical, NOT sing-song, NOT like jatra or stage drama, no musical rise and fall, no "
                     "exaggerated stress - the fear comes from the words and the silences")


GENERIC_FIRST = {"the", "a", "an", "old", "young", "mr", "mr.", "mrs", "mrs.", "dr", "dr.", "sri", "shri", "sree",
                 "srimati", "smt", "smt.", "ghost", "spirit", "little", "big", "baba", "ma", "the,"}


SPIRIT_ALIAS = {"পিশাচিনী": "pishachini", "पिशाचिनी": "pishachini", "পেত্নী": "petni", "পেতনি": "petni",
                "শাকচুন্নি": "shakchunni", "শাঁকচুন্নি": "shakchunni", "ডাইনি": "daini", "চুড়েল": "churel",
                "মধুসুন্দরী": "madhusundari", "মাতু পাগলি": "matu"}


def fix_speakers(story):
    """Every speaking person gets the right voice: a speaker written in Bengali or with a title ('সরলা পিসি')
    is matched to the character; someone who speaks but is missing from the list is added (a woman is never
    voiced by a man); a woman's title fixes a wrong gender. Narrator lines get a plain, grave delivery."""
    chars = [c for c in story.get("characters", []) if isinstance(c, dict) and c.get("name")]
    story["characters"] = chars

    def norm(s):
        return re.sub(r"\s+", " ", str(s or "")).strip().lower()

    def match(sp):
        s = norm(sp)
        if not s:
            return None
        for c in chars:
            keys = [norm(c["name"]), norm(c.get("name_local"))]
            for k in keys:
                if k and (k == s or re.search(rf"(?<!\w){re.escape(k)}(?!\w)", s)
                          or re.search(rf"(?<!\w){re.escape(s)}(?!\w)", k)
                          or (k.split()[0] == s.split()[0] and k.split()[0] not in GENERIC_FIRST)):
                    return c
        for bn, en in SPIRIT_ALIAS.items():          # "কর্ণপিশাচিনী" is the character "Karna Pishachini"
            if bn in s:
                for c in chars:
                    if en in norm(c["name"]):
                        return c
        return None
    fixed, added = 0, 0
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            sp = str(ln.get("speaker", "")).strip()
            if not sp or norm(sp).startswith("narrat") or sp in ("কথক", "সূত্রধর", "कथावाचक"):
                ln["speaker"] = "narrator"
                ln["delivery"] = NARRATOR_DELIVERY + (f"; feeling: {ln['emotion']}" if ln.get("emotion") else "")
                continue
            c = match(sp)
            if not c:
                fem = any(w in sp.lower() for w in FEMALE_WORDS) or is_woman({"name": sp})
                nm = re.sub(r"[^A-Za-z]", "", sp.split()[0]).lower() if re.search(r"[A-Za-z]", sp) else ""
                if not fem and nm and nm[-1] in "ai" and nm not in MALE_A_NAMES:
                    fem = True                       # Mala, Sarala, Mita, Rani ... (Bapi, Raja are men)
                latin = re.sub(r"[^A-Za-z ]", "", sp).strip() or f"Person{len(chars) + 1}"
                c = {"name": latin.title(), "name_local": sp, "gender": "female" if fem else "male", "age": "adult",
                     "kind": "human", "look": f"an ordinary Bengali {'woman' if fem else 'man'}"}
                chars.append(c)
                added += 1
            if c["name"] != sp:
                ln["speaker"] = c["name"]
                fixed += 1
    for c in chars:                                  # the right voice: gender AND age from the words about the person
        both = f"{c['name']} {c.get('name_local', '')}".lower()
        about = f"{both} {c.get('intro', '')} {c.get('intro_en', '')} {c.get('look', '')}".lower()
        g0, a0 = str(c.get("gender", "")).lower(), str(c.get("age", "")).lower()
        if is_woman(c):
            c["gender"] = "female"                    # a woman / a female spirit is NEVER voiced by a man
        elif g0.startswith("f") and any(w in both for w in MALE_WORDS):
            c["gender"] = "male"
        elif not g0:
            c["gender"] = "female" if any(w in about for w in (" woman", " girl", " mother", " wife", " lady")) else "male"
        if any(w in about for w in OLD_WORDS) or re.search(r"\b(?:[6-9]\d)\s*(?:years|-year)", about):
            c["age"] = "old"
        elif any(w in about for w in CHILD_WORDS) or re.search(r"\b(?:[2-9]|1[0-2])\s*(?:years|-year)", about):
            c["age"] = "child"
        elif any(w in about for w in (" student", " young", " college", "ছাত্র", "যুবক", "তরুণ", "छात्र", "नौजवान")):
            c["age"] = "young"
        elif a0 not in ("child", "young", "adult", "old"):
            c["age"] = "adult"
        if (c.get("gender"), c.get("age")) != (g0, a0):
            fixed += 1
    if fixed or added:
        log(f"  voices: {fixed} speaker name(s) matched / corrected, {added} missing speaker(s) added")


SERIES_RX = {   # the series name is added in front of the title once - never twice (or misspelt) inside it
    "karna": r"(?:কর্[ণন]া?\s*-?\s*পিশাচিনী|कर्[णन]ा?\s*-?\s*पिशाचिनी|करना\s*पिशाचिनी|karna\s*pi?sh?achini)",
    "taranath": r"(?:তারানাথ(?:\s*তান্ত্রিক)?|तारानाथ(?:\s*तांत्रिक)?|taranath(?:\s*tantrik)?)",
    "bhairab": r"(?:ভৈরব\s*ঠাকুর(?:ের)?(?:\s*কেস)?|भैरव\s*ठाकुर(?:\s*का)?(?:\s*केस)?|bhairab\s*thakur)",
}


def no_series_name(title, special):
    rx = SERIES_RX.get(special)
    if not rx:
        return title
    t = re.sub(rf"^\s*{rx}\s*(?:#?\s*[\d০-৯०-९]+)?\s*[:：।|\-–—]*\s*", "", str(title), flags=re.I).strip()
    t = re.sub(rf"\s*\|\s*[^|]*{rx}[^|]*", "", t, flags=re.I).strip()     # '... | তারানাথ তান্ত্রিক #2' in the middle too
    t = re.sub(r"\s*\|\s*", " | ", t)
    return t if len(t) >= 3 else title


def ensure_intros(story, cold=False):
    """Every person is introduced (name + who they are) the moment they ENTER the story. If the script forgot it,
    the narrator's intro line goes in just before their first line (for the cold-open scene 1: right after the
    time-bridge at the start of scene 2, so the hook stays fast). Ghosts keep their mystery."""
    chars = [c for c in story.get("characters", []) if isinstance(c, dict) and c.get("name")]
    scenes = story.get("scenes") or []
    if not chars or not scenes:
        return
    said = ""

    def known(c):
        keys = [str(c.get("name_local") or "").strip(), str(c["name"]).strip()]
        return any(k and k.split()[0] in said for k in keys)

    def words_of(t):
        return {w for w in re.sub(r"[^\w\u0980-\u09ff\u0900-\u097f]", " ", str(t)).split() if len(w) > 2}

    def introduced_here(c, lines, k):
        """the story itself names / describes the person in this line or the next two (10 Nov 2026: the intro was
        put just before 'দিব্যেন্দু সেন নামে কলকাতার এক প্রবীণ শব্দ গবেষক...' - the same thing said twice)"""
        ahead = " ".join(str(x.get("text", "")) for x in lines[k:k + 3])
        keys = [str(c.get("name_local") or "").strip(), str(c["name"]).strip()]
        named = any(kk and kk.split()[0] in ahead for kk in keys)
        iw = words_of(c.get("intro", ""))
        same = len(iw & words_of(ahead)) / len(iw) if iw else 0.0
        # named there AND described there (age, job, who they are) - or most of the intro's words are there anyway;
        # a mere mention of the name ('...ভৈরব ঠাকুরের ডেরায়') keeps the intro
        return (named and same >= 0.2) or same >= 0.35

    def intro_line(c):
        return {"speaker": "narrator", "emotion": "calm", "text": str(c["intro"]).strip(),
                "en": str(c.get("intro_en", "")), "intro_of": c["name"],
                "image": {"prompt": f"introduction shot of {c['name']}: {c.get('look', '')}", "characters": [c["name"]],
                          "people": [{"name": c["name"], "pose": "standing", "where": "middle",
                                      "doing": "looking at the camera", "feeling": "natural"}]}}
    late, added = [], 0
    for si, sc in enumerate(scenes):
        lines = sc.get("lines") or []
        out = []
        visible = [n for n in (sc.get("characters") or []) if isinstance(n, str)]
        for k, ln in enumerate(lines):
            if si == 1 and k == 1 and late:          # after scene 2's time-bridge: those of the cold open
                new_ = [intro_line(c) for c in late if c.get("intro") and not known(c)
                        and not introduced_here(c, lines, k)]
                out += new_
                added += len(new_)
                late = []
            sp = str(ln.get("speaker", ""))
            pic = ln.get("image") if isinstance(ln.get("image"), dict) else {}
            here = {sp} | set(visible if k == 0 else []) | set(pic.get("characters") or [])
            for c in chars:
                if c["name"] not in here or known(c) or not c.get("intro") or c.get("kind") == "ghost" \
                        or c in late or any(x.get("intro_of") == c["name"] for x in out):
                    continue
                if introduced_here(c, lines, k):     # the story introduces this person itself, right here
                    said += " " + str(c["name"]) + " " + str(c.get("name_local") or "")
                    continue
                if si == 0 and cold and k == 0:
                    late.append(c)
                else:
                    out.append(intro_line(c))
                    said += " " + str(c["intro"])
                    added += 1
            out.append(ln)
            said += " " + str(ln.get("text", ""))
        if si == 1 and late:                         # scene 2 had only one line
            new_ = [intro_line(c) for c in late if c.get("intro") and not known(c) and not introduced_here(c, lines, 1)]
            out[1:1] = new_
            added += len(new_)
            late = []
        sc["lines"] = out
    if added:
        log(f"  introduced {added} character(s) where they first enter")


def edit_story(story, lang, classic=False, brief="", outline="", chapter=None):
    """A second pass by a 'chief editor' (like a publisher's editor): scores the story and rewrites the weak parts
    - more fear, a fairer and bigger twist, logic, scenes flowing into each other, natural dialogue, correct
    language. Returns the better story, or the original if anything goes wrong."""
    if MOCK or env("EDITOR") == "0":
        return story
    key = env("GEMINI_API_KEY")
    if not key:
        return story
    L = LANGS[lang]
    words0 = sum(len(str(ln.get("text", "")).split()) for sc in story.get("scenes", []) for ln in sc.get("lines", []))
    rule = ("This is a retelling of a famous classic: do NOT change its events, characters or ending - improve only "
            "the telling (suspense, dialogue, sound, pictures, language)." if classic else
            "Improve the plot where it is weak by making it SIMPLER and truer: cut every extra secret, extra villain, "
            "coincidence and convenient discovery; one ghost with one reason; the ending must use only what was set "
            "up earlier. Cut loud, overwritten lines (piles of adjectives, shouting) - quiet and exact is scarier.")
    chapter_note = ""
    if chapter:                                       # (k, n, final): this is ONE chapter of a long story
        k_, n_, fin_ = chapter
        chapter_note = (f"\nIMPORTANT - THIS IS CHAPTER {k_} OF {n_} OF ONE LONG STORY, NOT A WHOLE STORY: judge the "
                        "STRUCTURE only inside this chapter. "
                        + ("" if k_ == 1 else "Do NOT add a hook line, a new beginning or a new introduction of known "
                                              "people - it continues from the previous chapter. ")
                        + ("" if fin_ else "Do NOT add a climax, a twist, an explanation or an ending - the story goes on "
                                           "in the next chapter; it must end on a cliffhanger. ")
                        + "Never add scenes from earlier or later in the story; time only moves forward.")
    prompt = f"""You are the chief editor of India's most successful horror audio-drama channel.
Here is a {L['name']} horror story script as JSON. First judge it honestly (1-10) on: real fear and dread, the twist
(surprising but fair), logic and consistency (names, time, place, who knows what), each scene flowing into the next,
natural dialogue with feeling (a radio thriller: mostly living dialogue, the narrator only bridges), a hook in the first lines, sound design that matches the words exactly, CHARACTERS
INTRODUCED (the first time anyone appears, the listener hears their NAME and WHO they are - relation or job - and
names are used often enough that the listener always knows who is speaking), CONTINUITY (one unbroken chain: every
scene follows from the scene before it - cause and effect, or a clear time/place bridge said aloud; no scene that
comes from nowhere; the story is told in time order from its real beginning - never a flash-forward),
TRUTH TO THE BELIEF (it must follow the research brief below exactly), PLOT HOLES (find EVERY decision a person
makes and check it is followed up in its own scene - he decides to leave: either he leaves, or we SEE why he
could not; nothing unexplained, no coincidence, every person acts like a real person; fix each hole by adding or
rewriting scenes), FRESH WORDS (no stock horror phrases - replace every worn-out line with a new, exact image
that belongs to this place; never the same image twice), STRUCTURE (a clear beginning in THIS story's own
way - its opening device kept, never a stock opening - in which the listener learns when, who, where from, why
and how; a full middle with at least three
escalating events (each one small, exact and believable - never stuffed); a clear end with climax, one fair twist and a resolution scene
that explains the whole mystery and what became of everyone - ADD the missing scenes if the beginning, middle or
end is thin or abrupt), and correct,
natural {L['name']} ({'pure Kolkata cholit Bengali, correct spelling' if lang == 'bn' else 'natural correct Hindi'}).
Then REWRITE every weak line and scene to make it a 10. {rule}{chapter_note}
Keep EXACTLY the same JSON structure and ALL keys (every scene, line, sfx, image, people, ghost_reveal, guess,
next_story...), the same characters with the same names and looks, and about the same length (no more than 10% longer - our videos have a fixed length).
Add one key "editor_scores": {{"fear": n, "twist": n, "logic": n, "flow": n, "structure": n, "names": n, "belief": n, "dialogue": n, "language": n}} with the
scores of YOUR improved version. Return ONLY the complete improved JSON.

{"RESEARCH BRIEF (true facts - the story must not contradict them):" + chr(10) + brief + chr(10) if brief else ""}
{"MASTER OUTLINE (the planned plot - the story must follow it):" + chr(10) + outline + chr(10) if outline else ""}
{"WORN-OUT LINES TO REPLACE (rewrite each with a fresh image):" + chr(10) + chr(10).join(find_cliches(story, lang)) + chr(10) if find_cliches(story, lang) else ""}
Add also the key "plot_holes_fixed": ["ENGLISH: each hole you found and how you fixed it"].
STORY JSON:
{json.dumps(story, ensure_ascii=False)}"""
    if chapter:                                       # a chapter: no 'whole story' structure demands at all
        prompt = re.sub(r"a hook in the first lines, ", "", prompt)
        prompt = re.sub(r"STRUCTURE \(a clear beginning:.*?end is thin or abrupt\)", "STRUCTURE (inside this chapter only: "
                        "its planned beats in order, each fully lived in scenes)", prompt, flags=re.S)
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json", "maxOutputTokens": 60000}}
    for model in gemini_models(key)[:4]:
        try:
            log(f"Editor checking the story with {model} ...")
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=360)
            if not r.ok:
                log(f"  editor: {model} {r.status_code}")
                continue
            new = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            sc = new.get("scenes") or []
            words = sum(len(str(ln.get("text", "")).split()) for s in sc for ln in s.get("lines", []) or [])
            if (new.get("title") and len(sc) >= max(6, int(len(story["scenes"]) * 0.8)) and
                    all(s.get("lines") for s in sc) and words >= words0 * 0.9):
                for k, v in story.items():               # anything the editor dropped stays as it was
                    new.setdefault(k, v)
                log(f"  editor improved the story ({words0} -> {words} words), scores: {new.get('editor_scores')}")
                return new
            log(f"  editor's version not complete enough ({len(sc)} scenes, {words} words) - keeping the original")
            return story
        except Exception as e:
            log(f"  editor ({model}) failed: {str(e)[:150]}")
    return story


TEXT_DAY_OUT = set()          # writing models whose free DAILY limit is used up (not tried again this run)
_post = requests.post


def _post_watch(url, *a, **k):
    """Every Gemini writing request: a model that answers 'daily limit reached' is skipped for the rest of the
    run - no more wasted requests (each refused one also counts) and no long waits on it."""
    r = _post(url, *a, **k)
    try:
        if r.status_code == 429 and ":generateContent" in str(url) and "tts" not in str(url):
            if re.search(r"PerDay|per_day|daily", r.text, re.I):
                mdl = str(url).split("/models/")[1].split(":")[0]
                if mdl not in TEXT_DAY_OUT:
                    TEXT_DAY_OUT.add(mdl)
                    log(f"  {mdl}: today's free limit is used up - the next model writes")
    except Exception:
        pass
    return r


requests.post = _post_watch


def gemini_models(key):
    tries = [env("GEMINI_MODEL")] if env("GEMINI_MODEL") else []
    tries.append("gemini-flash-latest")
    try:
        r = requests.get(f"{GEMINI_BASE}/models", headers={"x-goog-api-key": key},
                         params={"pageSize": 200}, timeout=30)
        names = []
        for m in r.json().get("models", []):
            n = m.get("name", "").replace("models/", "")
            if ("generateContent" in m.get("supportedGenerationMethods", []) and "flash" in n
                    and not any(x in n for x in ("image", "tts", "audio", "live", "embed", "exp"))):
                names.append(n)

        def ver(n):
            nums = re.findall(r"\d+(?:\.\d+)?", n)
            return (float(nums[0]) if nums else 0, "lite" not in n, "preview" not in n)
        tries += sorted(names, key=ver, reverse=True)
    except Exception as e:
        log("Could not list Gemini models:", e)
    tries += ["gemini-flash-lite-latest"]           # ('gemini-2.5-flash' was retired by Google: 404)
    out = []
    for t in tries:
        if t and t not in out and t not in TEXT_DAY_OUT:
            out.append(t)
    return out or tries[-1:]


# ----------------------------------------------------------------- famous writers' ghost stories (public domain)
# Only writers whose works are free to use in India (author died 60+ years ago, counted from 1 January after
# the death). Retold faithfully, with the writer and the book named at the start.
CLASSICS = [  # id, writer (bn, hi), book (bn, hi), story (bn, hi), English identification for the model
    ("tagore_kshudhita", ("রবীন্দ্রনাথ ঠাকুর", "रवींद्रनाथ टैगोर"), ("গল্পগুচ্ছ", "गल्पगुच्छ"),
     ("ক্ষুধিত পাষাণ", "क्षुधित पाषाण"), "Rabindranath Tagore's 'Kshudhita Pashan' (The Hungry Stones, 1895)"),
    ("tagore_monihara", ("রবীন্দ্রনাথ ঠাকুর", "रवींद्रनाथ टैगोर"), ("গল্পগুচ্ছ", "गल्पगुच्छ"),
     ("মণিহারা", "मणिहारा"), "Rabindranath Tagore's 'Monihara' (The Lost Jewels, 1898)"),
    ("tagore_kankal", ("রবীন্দ্রনাথ ঠাকুর", "रवींद्रनाथ टैगोर"), ("গল্পগুচ্ছ", "गल्पगुच्छ"),
     ("কঙ্কাল", "कंकाल"), "Rabindranath Tagore's 'Kankal' (The Skeleton, 1892)"),
    ("tagore_nishithe", ("রবীন্দ্রনাথ ঠাকুর", "रवींद्रनाथ टैगोर"), ("গল্পগুচ্ছ", "गल्पगुच्छ"),
     ("নিশীথে", "निशीथे"), "Rabindranath Tagore's 'Nishithe' (In the Night, 1894)"),
    ("tagore_jibito", ("রবীন্দ্রনাথ ঠাকুর", "रवींद्रनाथ टैगोर"), ("গল্পগুচ্ছ", "गल्पगुच्छ"),
     ("জীবিত ও মৃত", "जीवित और मृत"), "Rabindranath Tagore's 'Jibito o Mrito' (The Living and the Dead, 1892)"),
    ("bibhuti_taranath", ("বিভূতিভূষণ বন্দ্যোপাধ্যায়", "विभूतिभूषण बंद्योपाध्याय"), ("তারানাথ তান্ত্রিক", "तारानाथ तांत्रिक"),
     ("তারানাথ তান্ত্রিকের গল্প", "तारानाथ तांत्रिक की कहानी"),
     "Bibhutibhushan Bandyopadhyay's original 'Taranath Tantriker Golpo' (the first Taranath Tantrik story, "
     "Taranath's youth and Madhusundari Devi) - NOT the later stories by his son Taradas"),
    ("bibhuti_rankini", ("বিভূতিভূষণ বন্দ্যোপাধ্যায়", "विभूतिभूषण बंद्योपाध्याय"), ("", ""),
     ("রঙ্কিনী দেবীর খড়্গ", "रंकिणी देवी का खड्ग"), "Bibhutibhushan Bandyopadhyay's 'Rankini Debir Khorgo'"),
    ("bibhuti_abhishapta", ("বিভূতিভূষণ বন্দ্যোপাধ্যায়", "विभूतिभूषण बंद्योपाध्याय"), ("", ""),
     ("অভিশপ্ত", "अभिशप्त"), "Bibhutibhushan Bandyopadhyay's 'Abhishapta'"),
    ("bibhuti_medal", ("বিভূতিভূষণ বন্দ্যোপাধ্যায়", "विभूतिभूषण बंद्योपाध्याय"), ("", ""),
     ("মেডেল", "मेडल"), "Bibhutibhushan Bandyopadhyay's ghost story 'Medal'"),
    ("trailokya_lullu", ("ত্রৈলোক্যনাথ মুখোপাধ্যায়", "त्रैलोक्यनाथ मुखोपाध्याय"), ("ভূত ও মানুষ", "भूत और मानुष"),
     ("লুল্লু", "लुल्लु"), "Trailokyanath Mukhopadhyay's 'Lullu' (from Bhoot o Manush)"),
    ("parashuram_bhushondi", ("পরশুরাম", "परशुराम"), ("গড্ডলিকা", "गड्डलिका"),
     ("ভুশণ্ডীর মাঠে", "भुशंडी के मैदान में"), "Parashuram (Rajshekhar Basu)'s 'Bhushondir Mathe' (from Gaddalika)"),
]
WORLD_CLASSICS = [  # world classics (writers who died long ago - free to use in India), told 'based on'
    ('poe_telltale', ('এডগার অ্যালান পো', 'एडगर एलन पो'), ('', ''), ('দ্য টেল-টেল হার্ট', 'द टेल-टेल हार्ट'), "Edgar Allan Poe's 'The Tell-Tale Heart' (1843)", True),
    ('jacobs_paw', ('ডব্লিউ. ডব্লিউ. জেকবস', 'डब्ल्यू. डब्ल्यू. जैकब्स'), ('', ''), ('বাঁদরের থাবা', 'बंदर का पंजा'), "W. W. Jacobs' 'The Monkey's Paw' (1902)", True),
    ('dickens_signal', ('চার্লস ডিকেন্স', 'चार्ल्स डिकेंस'), ('', ''), ('সিগন্যালম্যান', 'सिग्नलमैन'), "Charles Dickens' 'The Signal-Man' (1866)", True),
    ('kipling_rickshaw', ('রাডইয়ার্ড কিপলিং', 'रुडयार्ड किपलिंग'), ('', ''), ('ভুতুড়ে রিকশা', 'भुतहा रिक्शा'), "Rudyard Kipling's 'The Phantom Rickshaw' (1885, Shimla)", True),
    ('stoker_judge', ('ব্রাম স্টোকার', 'ब्रैम स्टोकर'), ('', ''), ('জজসাহেবের বাড়ি', 'जज का मकान'), "Bram Stoker's 'The Judge's House' (1891)", True),
    ('poe_blackcat', ('এডগার অ্যালান পো', 'एडगर एलन पो'), ('', ''), ('কালো বিড়াল', 'काली बिल्ली'), "Edgar Allan Poe's 'The Black Cat' (1843) - without cruelty details", True),
    ('mrjames_whistle', ('এম. আর. জেমস', 'एम. आर. जेम्स'), ('', ''), ('বাঁশি বাজালেই আসব', 'सीटी बजाओ, मैं आऊँगा'), "M. R. James' 'Oh, Whistle, and I'll Come to You, My Lad' (1904)", True),
    ('kipling_owntrue', ('রাডইয়ার্ড কিপলিং', 'रुडयार्ड किपलिंग'), ('', ''), ('আমার নিজের সত্যি ভূতের গল্প', 'मेरी अपनी सच्ची भूत-कथा'), "Rudyard Kipling's 'My Own True Ghost Story' (1888, an Indian dak-bungalow)", True),
    ('crawford_upper', ('এফ. ম্যারিয়ন ক্রফোর্ড', 'एफ. मैरियन क्रॉफ़र्ड'), ('', ''), ('ওপরের বার্থ', 'ऊपर की बर्थ'), "F. Marion Crawford's 'The Upper Berth' (1886)", True),
    ('poe_usher', ('এডগার অ্যালান পো', 'एडगर एलन पो'), ('', ''), ('আশার বংশের পতন', 'अशर वंश का पतन'), "Edgar Allan Poe's 'The Fall of the House of Usher' (1839)", True),
    ('maupassant_horla', ('গী দ্য মোপাসাঁ', 'गी द मोपासाँ'), ('', ''), ('লে অর্লা', 'ला होर्ला'), "Guy de Maupassant's 'Le Horla' (1887)", True),
    ('benson_tower', ('ই. এফ. বেনসন', 'ई. एफ. बेन्सन'), ('', ''), ('মিনারের ঘর', 'मीनार का कमरा'), "E. F. Benson's 'The Room in the Tower' (1912)", True),
    ('mrjames_runes', ('এম. আর. জেমস', 'एम. आर. जेम्स'), ('', ''), ('অভিশপ্ত রুন', 'शापित रून'), "M. R. James' 'Casting the Runes' (1911)", True),
    ('gogol_viy', ('নিকোলাই গোগোল', 'निकोलाई गोगोल'), ('', ''), ('ভিই', 'वीय'), "Nikolai Gogol's 'Viy' (1835)", True),
    ('saki_window', ('সাকি', 'साकी'), ('', ''), ('খোলা জানালা', 'खुली खिड़की'), "Saki's 'The Open Window' (1914)", True),
    ('stevenson_snatcher', ('রবার্ট লুই স্টিভেনসন', 'रॉबर्ट लुई स्टीवेन्सन'), ('', ''), ('লাশচোর', 'लाश-चोर'), "Robert Louis Stevenson's 'The Body Snatcher' (1884)", True),
    ('gaskell_nurse', ('এলিজাবেথ গাসকেল', 'एलिज़ाबेथ गैस्केल'), ('', ''), ('বুড়ি দাইমার গল্প', 'बूढ़ी आया की कहानी'), "Elizabeth Gaskell's 'The Old Nurse's Story' (1852)", True),
    ('poe_masque', ('এডগার অ্যালান পো', 'एडगर एलन पो'), ('', ''), ('লাল মৃত্যুর মুখোশ', 'लाल मौत का नक़ाब'), "Edgar Allan Poe's 'The Masque of the Red Death' (1842)", True),
    ('mrjames_lost', ('এম. আর. জেমস', 'एम. आर. जेम्स'), ('', ''), ('হারানো হৃদয়', 'खोए हुए दिल'), "M. R. James' 'Lost Hearts' (1895) - without harm details to children", True),
    ('harvey_hand', ('ডব্লিউ. এফ. হার্ভে', 'डब्ल्यू. एफ. हार्वे'), ('', ''), ('পাঁচ আঙুলের দানব', 'पाँच उँगलियों वाला दानव'), "W. F. Harvey's 'The Beast with Five Fingers' (1919)", True),
    ('lefanu_tea', ('শেরিডান লে ফানু', 'शेरिडन ले फ़ानू'), ('', ''), ('সবুজ চা', 'हरी चाय'), "Sheridan Le Fanu's 'Green Tea' (1869)", True),
    ('doyle_pole', ('আর্থার কোনান ডয়েল', 'आर्थर कॉनन डॉयल'), ('', ''), ('পোল-স্টারের ক্যাপ্টেন', 'पोल-स्टार का कप्तान'), "Arthur Conan Doyle's 'The Captain of the Pole-Star' (1883)", True),
    ('irving_sleepy', ('ওয়াশিংটন আরভিং', 'वॉशिंगटन इरविंग'), ('', ''), ('স্লিপি হলোর মুণ্ডহীন ঘোড়সওয়ার', 'स्लीपी हॉलो का बिना सिर वाला घुड़सवार'), "Washington Irving's 'The Legend of Sleepy Hollow' (1820)", True),
    ('wilde_canterville', ('অস্কার ওয়াইল্ড', 'ऑस्कर वाइल्ड'), ('', ''), ('ক্যান্টারভিলের ভূত', 'कैंटरविल का भूत'), "Oscar Wilde's 'The Canterville Ghost' (1887)", True),
]
_BN = [c + (False,) for c in CLASSICS]
CLASSICS = [x for pair in zip(_BN, WORLD_CLASSICS) for x in pair] + _BN[len(WORLD_CLASSICS):] + \
    WORLD_CLASSICS[len(_BN):]        # Bengali and world classics in turn
CLASSIC_RULE = (
    "\nFAMOUS CLASSIC (very important): this video retells {en} - a public-domain classic. Tell THAT story "
    "faithfully: the same events in the same order, the same characters and their relations, the same place and "
    "era, the same mystery and the same ending - nothing invented that changes the plot (this overrides the rules "
    "about inventing your own plot; build the hook and the fear through suspense, not by changing events). You "
    "only dramatize it: natural spoken dialogue for the characters, sound, pictures and suspense, in today's "
    "simple spoken {lang} (if the original's language is old-fashioned, keep the meaning but tell it the way "
    "people speak today). Begin "
    "where the original begins, in the same order (the writer is credited separately before the story), with one "
    "short chilling hook line first, and introduce every character by name and who they are when they enter. Use the original title as the title. If you do "
    "NOT remember this story well enough to retell it faithfully, return ONLY this JSON: {{\"unknown\": true}}.\n")
MASTER_STYLE = (
    "\nCRAFT OF THE GREAT BENGALI HORROR WRITERS: write with the atmosphere of Bibhutibhushan's Taranath, "
    "Hemendra Kumar Roy, Sharadindu's Baroda and Satyajit Ray's ghost stories - a slow, REALISTIC build-up in "
    "ordinary life, exact everyday detail, every event with a believable cause, people who act like real people, "
    "logic that holds to the end, and the supernatural entering quietly. Never retell or closely follow any "
    "copyrighted modern book, film or series (a folk legend or the SOURCE STORY given is fine). "
    "No call, exclamation or catchphrase over and over: a name called out ('ঠাকুরমশাই!', 'মা গো!') at most twice "
    "in the whole story - every line must say something new.\n"
    "REAL PEOPLE, REAL TALK (it must feel as if real people lived it): people speak to each other the way Bengalis "
    "really do - by first name or pet name (ডাকনাম), or by the relation (দাদা, দিদি, কাকু, মাসিমা, বৌদি, মামা, "
    "স্যার, ডাক্তারবাবু, মাস্টারমশাই) - NEVER by full name with surname, and they do not say the other person's name in "
    "every line; an elder may be called by surname + 'মশাই'. The storyteller says a person's full name only once, "
    "when he or she first comes in, then the first name. Half sentences, interruptions, small everyday worries "
    "(the bus fare, the electricity bill, a child's exam), exact real places (a real para, a real bus route, a real "
    "shop sign), exact times; people are not brave or wise in every line.\n"
    "NO STOCK LINES: every story begins in its OWN way and has its own sentences - never a ready-made line that "
    "could fit any story (like 'the day had begun like any ordinary day', 'little did they know', 'that night "
    "changed everything'): show it with this story's own concrete detail instead.\n"
    "HOW A REAL BENGALI GHOST STORY IS BUILT (v103 - this matters more than every other rule):\n"
    "- SAY EVERYTHING ONCE: no fact, warning, description, fear or question is told a second time, not even in other "
    "words; people do not keep calling the same name or repeating the same sentence; the narrator never retells what "
    "a character has just said. After the resolution and the last chilling line the story is OVER - no second "
    "ending, no new event, no new night after it.\n"
    "- ONE simple spine: one ordinary person, one place, one ghost with ONE reason (what it wants never changes) "
    "and ONE rule of how it acts. The story is about that person and that ghost - nothing else.\n"
    "- At most 4 speaking people. ONE human secret in the whole story at most (it is the twist) - nobody else has "
    "a hidden theft, plan or crime. No second twist, no extra villain.\n"
    "- The proportions: first 35% = an ordinary, warm, believable life and small wrong notes that people explain "
    "away (the ghost is NOT seen); 35-70% = the wrong notes come closer and become personal, the past is "
    "found out step by step; 70-90% = the one terrible night, face to face; last 10% = quiet resolution and a "
    "soft, cold last line.\n"
    "- SET UP, THEN PAY OFF: whatever saves or dooms the hero at the end (an object, a ritual, a word, a fact) is "
    "shown or told clearly in the first half. Nothing is found by chance just when it is needed (no newspaper "
    "lying there, no letter that falls out) and no one 'remembers' a rule nobody said before.\n"
    "- RESTRAINT IS WHAT FRIGHTENS: plain, exact words; at most one adjective for a thing; no piles of gore; "
    "exclamation marks rare (about one in ten lines); people whisper and hesitate more than they shout. The "
    "ghost speaks very little (at most 6 short lines in the whole story) and is seen only in pieces until the end.\n"
    "- Every line must make sense to a Bengali listener: real words, real objects, nothing that only sounds "
    "dramatic. If the storyteller opens with a frame ('I am...', 'this letter...'), the frame closes at the end.\n")


LONG_MIN = float(os.environ.get("HORROR_MINUTES") or 20)     # (28 Nov 2026: the MAXIMUM - a story is as long as it needs)


def story_floor_min():
    """the shortest a story may be (minutes): 8 by default - YouTube places mid-roll ads only in videos of 8+ minutes"""
    try:
        return max(5.0, min(LONG_MIN, float(os.environ.get("MIN_STORY_MINUTES") or 8)))
    except ValueError:
        return 8.0
SLOT_MINUTES = {10: 15.0, 14: 20.0, 20: 20.0}       # v113: both stories about 20 minutes      # every character in the Gemini voice fits the free limit
os.environ.setdefault("VOICE_MAX", "240")        # Gemini may take its time for a long story (it is the best voice)
os.environ.setdefault("VOICE_RESERVE", "60")     # ... but leaves an hour for making and posting the video
JOB_START = time.time()                          # GitHub stops a job after 6 hours - we must finish well before


def job_minutes_left():
    return (float(env("JOB_LIMIT_MINUTES") or 350) * 60 - (time.time() - JOB_START)) / 60


def fix_language(story, lang):
    """Every spoken line must be in the story's language: a line the writer left in English (or mostly Latin
    letters) is translated - a Bengali radio drama that suddenly speaks English breaks the spell."""
    script = r"[\u0980-\u09FF]" if lang == "bn" else r"[\u0900-\u097F]"
    bad = []
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            t = str(ln.get("text", "")).strip()
            lat = len(re.findall(r"[A-Za-z]", t))
            loc = len(re.findall(script, t))
            if t and ((lat > 6 and lat > loc) or re.search(r"[A-Za-z]{2,}(?:[\s,.'-]+[A-Za-z]{2,}){2,}", t)):
                bad.append((i, j, t))
    if not bad:
        return
    key = env("GEMINI_API_KEY")
    if MOCK or not key:
        return
    rows = [{"k": k, "text": t[:400]} for k, (_i, _j, t) in enumerate(bad[:80])]
    prompt = (f"Translate each line into natural spoken {LANGS[lang]['name']} for a radio drama"
              + (" (pure Kolkata cholit bhasha)" if lang == "bn" else "") + ". Keep names. Answer ONLY JSON: "
              "[{\"k\": number, \"text\": \"translated line\"}]\n" + json.dumps(rows, ensure_ascii=False))
    for model in gemini_models(key):
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}},
                              timeout=180)
            if not r.ok:
                continue
            out = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            n = 0
            for o in out if isinstance(out, list) else []:
                try:
                    i, j, old = bad[int(o["k"])]
                except Exception:
                    continue
                t = str(o.get("text", "")).strip()
                if t and re.search(script, t):
                    ln = story["scenes"][i]["lines"][j]
                    ln.setdefault("en", old)
                    ln["text"] = t
                    n += 1
            log(f"  language check: {n} of {len(bad)} English line(s) put into {LANGS[lang]['name']}")
            return
        except Exception as e:
            log("  language check:", str(e)[:100])
    # no model answered: an English line is better left out than read out in English
    for i, j, _t in sorted(bad, reverse=True):
        del story["scenes"][i]["lines"][j]
    log(f"  language check: {len(bad)} English line(s) left out")


_EN_TO_BN_WORDS = {
    "hospital": "হাসপাতাল", "ward": "ওয়ার্ড", "doctor": "ডাক্তার", "nurse": "নার্স", "police": "পুলিশ",
    "station": "স্টেশন", "platform": "প্ল্যাটফর্ম", "train": "ট্রেন", "local": "লোকাল", "bus": "বাস",
    "tram": "ট্রাম", "auto": "অটো", "toto": "টোটো", "bike": "বাইক", "motorcycle": "মোটরসাইকেল",
    "cycle": "সাইকেল", "bicycle": "সাইকেল", "car": "গাড়ি", "taxi": "ট্যাক্সি", "driver": "ড্রাইভার",
    "phone": "ফোন", "mobile": "মোবাইল", "call": "কল", "torch": "টর্চ", "flashlight": "টর্চলাইট",
    "lantern": "হারিকেন", "room": "ঘর", "door": "দরজা", "window": "জানলা", "gate": "গেট",
    "office": "অফিস", "file": "ফাইল", "diary": "ডায়েরি", "register": "রেজিস্টার", "morgue": "মর্গ",
    "drawer": "ড্রয়ার", "hostel": "হোস্টেল", "flat": "ফ্ল্যাট", "lift": "লিফট", "floor": "তলা",
    "emergency": "ইমার্জেন্সি", "duty": "ডিউটি", "night": "রাত", "shift": "শিফট", "guard": "গার্ড",
    "darwan": "দারোয়ান", "sir": "স্যার", "madam": "ম্যাডাম", "sorry": "সরি", "hello": "হ্যালো",
    "please": "প্লিজ", "ok": "ঠিক আছে", "okay": "ঠিক আছে", "yes": "হ্যাঁ", "no": "না",
    "number": "নম্বর", "bypass": "বাইপাস", "junction": "জংশন", "bridge": "ব্রিজ", "road": "রোড",
    "forest": "জঙ্গল", "bungalow": "বাংলো", "hotel": "হোটেল", "school": "স্কুল", "college": "কলেজ",
    "market": "বাজার", "temple": "মন্দির", "ghost": "ভূত", "shadow": "ছায়া", "blood": "রক্ত",
    "mirror": "আয়না", "clock": "ঘড়ি", "radio": "রেডিও", "camera": "ক্যামেরা", "photo": "ছবি",
}

_EN_TO_HI_WORDS = {
    "hospital": "अस्पताल", "ward": "वार्ड", "doctor": "डॉक्टर", "nurse": "नर्स", "police": "पुलिस",
    "station": "स्टेशन", "platform": "प्लेटफ़ॉर्म", "train": "ट्रेन", "bus": "बस", "auto": "ऑटो",
    "toto": "टोटो", "bike": "बाइक", "cycle": "साइकिल", "driver": "ड्राइवर", "phone": "फ़ोन",
    "torch": "टॉर्च", "room": "कमरा", "door": "दरवाज़ा", "window": "खिड़की", "office": "दफ़्तर",
    "diary": "डायरी", "morgue": "मुर्दाघर", "emergency": "इमरजेंसी", "duty": "ड्यूटी",
    "guard": "गार्ड", "sir": "सर", "hello": "हैलो", "number": "नंबर", "hotel": "होटल",
}


def _transliterate_en_token(word, lang):
    """Fallback converter so ZERO English/Latin words are ever spoken aloud by TTS."""
    low = word.lower()
    mp = _EN_TO_BN_WORDS if lang == "bn" else _EN_TO_HI_WORDS
    if low in mp:
        return mp[low]
    if lang != "bn":
        return ""
    # Simple phonetic Latin -> Bengali script fallback for proper nouns / loanwords
    s = low
    digraphs = [
        ("sh", "শ"), ("ch", "চ"), ("th", "থ"), ("ph", "ফ"), ("bh", "ভ"), ("gh", "ঘ"),
        ("kh", "খ"), ("dh", "ধ"), ("jh", "ঝ"), ("ng", "ং"), ("oo", "উ"), ("ee", "ই"),
    ]
    for a, b in digraphs:
        s = s.replace(a, b)
    chars = {
        "a": "আ", "b": "ব", "c": "ক", "d": "ড", "e": "এ", "f": "ফ", "g": "গ", "h": "হ",
        "i": "ই", "j": "জ", "k": "ক", "l": "ল", "m": "ম", "n": "ন", "o": "ও", "p": "প",
        "q": "ক", "r": "র", "s": "স", "t": "ট", "u": "উ", "v": "ভ", "w": "ও", "x": "ক্স",
        "y": "য়", "z": "জ",
    }
    out = "".join(chars.get(ch, "") for ch in s)
    return out or "সেটা"


def purify_spoken_language(story, lang):
    """Ensure ZERO English words remain inside spoken `text` or `voice_text` (even single English loanwords
    like 'ward', 'doctor', 'flashlight' are converted into natural Bengali/Hindi script before TTS)."""
    script = r"[\u0980-\u09FF]" if lang == "bn" else r"[\u0900-\u097F]"
    dirty = []
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            t = str(ln.get("text", "")).strip()
            vt = str(ln.get("voice_text", "")).strip()
            vt_no_tags = re.sub(r"<[^>]{1,30}>", " ", vt)
            if re.search(r"[A-Za-z]{2,}", t) or re.search(r"[A-Za-z]{2,}", vt_no_tags):
                dirty.append((i, j, t))
    if not dirty:
        return 0
    key = env("GEMINI_API_KEY")
    if not MOCK and key:
        rows = [{"k": k, "text": t[:400]} for k, (_i, _j, t) in enumerate(dirty[:90])]
        prompt = (
            f"Rewrite each line so that EVERY SINGLE WORD is in {LANGS[lang]['name']} script "
            + ("(Bengali script, pure natural Kolkata cholit; transliterate loanwords like ওয়ার্ড, ডাক্তার, টর্চ into Bengali script)"
               if lang == "bn" else "(Devanagari script; transliterate loanwords into Hindi script)")
            + '. Leave ZERO English/Latin letters (A-Z) anywhere in the text. Keep the exact meaning and emotion. '
            + 'Answer ONLY JSON: [{"k": number, "text": "cleaned line"}]\n'
            + json.dumps(rows, ensure_ascii=False)
        )
        for model in gemini_models(key)[:3]:
            try:
                r = requests.post(
                    f"{GEMINI_BASE}/models/{model}:generateContent",
                    headers={"x-goog-api-key": key},
                    json={"contents": [{"parts": [{"text": prompt}]}],
                          "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}},
                    timeout=180,
                )
                if not r.ok:
                    continue
                out = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                for o in out if isinstance(out, list) else []:
                    try:
                        i, j, old = dirty[int(o["k"])]
                    except Exception:
                        continue
                    nt = str(o.get("text", "")).strip()
                    if nt and re.search(script, nt) and not re.search(r"[A-Za-z]{2,}", nt):
                        ln = story["scenes"][i]["lines"][j]
                        ln.setdefault("en", old)
                        ln["text"] = nt
                        ln.pop("voice_text", None)
                break
            except Exception:
                continue

    # Deterministic cleanup pass: replace any remaining [A-Za-z]+ tokens in text & voice_text (outside <tags>)
    fixed = 0
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            t = str(ln.get("text", ""))
            if re.search(r"[A-Za-z]{2,}", t):
                t2 = re.sub(r"[A-Za-z]+(?:-[A-Za-z]+)*", lambda m: _transliterate_en_token(m.group(0), lang), t)
                t2 = re.sub(r"\s{2,}", " ", t2).strip()
                if t2 and t2 != t:
                    ln.setdefault("en", t)
                    ln["text"] = t2
                    fixed += 1
            if ln.get("voice_text"):
                vt = str(ln["voice_text"])
                parts_vt = re.split(r"(<[^>]{1,30}>)", vt)
                for pi in range(0, len(parts_vt), 2):
                    if re.search(r"[A-Za-z]{2,}", parts_vt[pi]):
                        parts_vt[pi] = re.sub(
                            r"[A-Za-z]+(?:-[A-Za-z]+)*",
                            lambda m: _transliterate_en_token(m.group(0), lang),
                            parts_vt[pi],
                        )
                ln["voice_text"] = re.sub(r"\s{2,}", " ", "".join(parts_vt)).strip()
    if fixed:
        log(f"  language purifier: {fixed} line(s) cleaned so ZERO English words are spoken aloud")
    return fixed


NON_BENGALI_HINTS = (
    "non-bengali", "non bengali", "hindi", "marwari", "bihari", "up ", "uttar pradesh", "rajasthani",
    "nepali", "gujarati", "punjabi", "darwan", "watchman", "guard", "seth", "lala", "singh", "tiwari",
    "pandey", "sharma", "verma", "agarwal", "maheshwari", "jaiswal", "yadav", "thapa", "bahadur",
    "মাড়োয়ারি", "বিহারি", "হিন্দিভাষী", "অবাঙালি", "দারোয়ান", "শেঠজি", "লালাজি",
)


def character_dialect_pass(story, lang):
    """Character-wise language & speech adaptation:
      * Identifies each character's natural speech register (`speech_style`: `kolkata_cholit`, `rural_bengali`,
        `elderly_formal`, `child_innocent`, or `non_bengali_hindi_mixed`).
      * For non-Bengali characters in a Bengali story (e.g. Marwari merchant, Bihari darwan/driver, Hindi-speaking
        officer/visitor), adapts their lines into authentic Hindi-mixed Bengali written in Bengali script
        (e.g. 'আরে বাবুজি, হামি তো আগেই বলেছিলাম ওদিকে যাবেন না, বহুত খতরনাক জায়গা হ্যায় ওটা!')."""
    chars = [c for c in (story.get("characters") or []) if isinstance(c, dict) and c.get("name")]
    if not chars:
        return 0
    non_bn = {}
    for c in chars:
        about = f"{c.get('name', '')} {c.get('name_local', '')} {c.get('look', '')} {c.get('intro', '')} {c.get('intro_en', '')}".lower()
        st = str(c.get("speech_style") or "").lower()
        if "non_bengali" in st or any(h in about for h in NON_BENGALI_HINTS):
            c["speech_style"] = "non_bengali_hindi_mixed"
            non_bn[str(c["name"]).lower()] = c
        elif not st:
            ag = age_group(c.get("age", "adult"))
            if ag == "old":
                c["speech_style"] = "elderly_formal"
            elif ag == "child":
                c["speech_style"] = "child_innocent"
            elif any(w in about for w in ("village", "farmer", "fisherman", "boatman", "গ্রাম", "চাষি", "মাঝি")):
                c["speech_style"] = "rural_bengali"
            else:
                c["speech_style"] = "kolkata_cholit"

    if lang != "bn" or not non_bn:
        return 0

    targets = []
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            spk = str(ln.get("speaker", "")).strip().lower()
            if spk in non_bn and str(ln.get("text", "")).strip():
                targets.append((i, j, non_bn[spk]["name"], str(ln["text"]).strip()))
    if not targets:
        return 0

    key = env("GEMINI_API_KEY")
    if MOCK or not key:
        return 0
    rows = [{"k": k, "speaker": spk, "text": tx[:320]} for k, (_i, _j, spk, tx) in enumerate(targets[:50])]
    prompt = (
        "In this Bengali horror audio drama, the speakers below are NON-BENGALI characters living/working in Bengal "
        "(such as a Marwari businessman, Bihari/UP darwan or driver, or Hindi-speaking officer). Rewrite their lines "
        "in BENGALI SCRIPT the exact way a non-Bengali speaks Bengali mixed with Hindi in real life (natural Hindi-mixed "
        "Bengali like 'আরে বাবুজি, হামি তো আগেই বলেছিলাম ওদিকে যাবেন না, বহুত খতরনাক জায়গা হ্যায় ওটা!'). "
        "Keep the exact plot meaning, emotion, and length; use ONLY Bengali script (NO English/Devanagari letters). "
        + 'Answer ONLY JSON: [{"k": number, "text": "adapted line"}]\n'
        + json.dumps(rows, ensure_ascii=False)
    )
    changed = 0
    for model in gemini_models(key)[:3]:
        try:
            r = requests.post(
                f"{GEMINI_BASE}/models/{model}:generateContent",
                headers={"x-goog-api-key": key},
                json={"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"temperature": 0.45, "responseMimeType": "application/json"}},
                timeout=180,
            )
            if not r.ok:
                continue
            out = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            for o in out if isinstance(out, list) else []:
                try:
                    i, j, _spk, _old = targets[int(o["k"])]
                except Exception:
                    continue
                nt = str(o.get("text", "")).strip()
                if nt and re.search(r"[\u0980-\u09FF]", nt) and not re.search(r"[A-Za-z]{2,}", nt):
                    ln = story["scenes"][i]["lines"][j]
                    ln["text"] = nt
                    ln.pop("voice_text", None)
                    changed += 1
            break
        except Exception:
            continue
    if changed:
        log(f"  character dialect: {changed} line(s) adapted for non-Bengali speaker(s) (Hindi-mixed Bengali)")
    return changed


def production_blueprint_with_writer_loop(story, lang):
    """Story-to-Production Assistant + Writer Feedback Loop:
      1. The Production Assistant reads the whole story scene by scene and line by line to extract every visual
         element, prop, vehicle, location, weather, character position/posture, facing/gaze, and body/hand movement.
      2. Wherever any scene or line lacks clear visual/movement detail (`is_clear == false`), the Assistant sends
         explicit questions back to the Writer, who enriches those scenes/lines with concrete physical action and
         prop details so the 2.5D animation engine knows exactly what to build and animate."""
    scenes = story.get("scenes") or []
    if not scenes:
        return
    key = env("GEMINI_API_KEY")
    if MOCK or not key or env("PRODUCTION_ASSISTANT") == "0":
        return

    chars_summary = [
        {"name": c.get("name"), "gender": c.get("gender"), "age": c.get("age"), "kind": c.get("kind"),
         "speech_style": c.get("speech_style", ""), "look": str(c.get("look", ""))[:140]}
        for c in (story.get("characters") or []) if isinstance(c, dict) and c.get("name")
    ]
    digest = []
    for i, sc in enumerate(scenes):
        digest.append({
            "scene": i,
            "place": str(sc.get("place", ""))[:140],
            "action": str(sc.get("action", ""))[:220],
            "mood": str(sc.get("mood", "creepy")),
            "lines": [
                {"line": j, "speaker": ln.get("speaker", "narrator"),
                 "text": str(ln.get("en") or ln.get("text", ""))[:180],
                 "action": str(ln.get("action", ""))[:100],
                 "img": str((ln.get("image") or {}).get("prompt", ""))[:140]}
                for j, ln in enumerate(sc.get("lines") or [])
            ],
        })

    assistant_prompt = (
        "You are the Lead Cartoon Production Assistant for a 2.5D Bengali horror animated series. Read the entire story "
        "scene by scene and extract EVERYTHING needed to build and animate each scene accurately.\n"
        "Valid locations: ['ghar','village_courtyard','shmashan','bansh_bon','pukur_ghat','station','village_road',"
        "'city_street','boat','market','temple','mountain','seaside','school','train_inside','bus_inside','tram_inside'].\n"
        "Valid vehicles: ['cycle','bike','toto','auto','bus','tram','train','boat','palki','none'].\n"
        "Valid movements: ['walk','run','sit','stand','ride','lean_out','jump','dance','fall','bow','look_back',"
        "'recoil','tremble','ghost_float','idle'].\n"
        "Valid gestures: ['point','namaste','wave','think','shrug','scared','arms_crossed','none'].\n"
        'IMPORTANT: If ANY scene or line is vague or missing concrete visual/action/spatial detail so an animator '
        'would not know what props, vehicle, posture, or movement to draw, set "is_clear": false and write in '
        '"ask_writer" what exact physical detail the Writer must add.\n'
        'Return ONLY JSON:\n'
        '{"scenes": [{"scene": 0, "location_id": "...", "room_kind": "", "hour": 22.0, '
        '"weather": ["fog"], "vehicle": "none", "lean_out_window": false, '
        '"props": ["brass lantern", "rusted lock"], "hair_wind": 1.0, "is_clear": true, '
        '"ask_writer": "", "line_specs": [{"line": 0, "listener": "name or \'\'", '
        '"movement": "idle", "gesture": "none", "emotion": "normal", "camera": "two_shot", '
        '"visual_detail": "exact English frame description"}]}]}\n'
        f"CAST: {json.dumps(chars_summary, ensure_ascii=False)}\n"
        f"STORY: {json.dumps(digest, ensure_ascii=False)}"
    )

    spec_data = None
    for model in gemini_models(key)[:3]:
        try:
            r = requests.post(
                f"{GEMINI_BASE}/models/{model}:generateContent",
                headers={"x-goog-api-key": key},
                json={"contents": [{"parts": [{"text": assistant_prompt}]}],
                      "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json", "maxOutputTokens": 32000}},
                timeout=240,
            )
            if r.ok:
                spec_data = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                if isinstance(spec_data, dict) and spec_data.get("scenes"):
                    break
        except Exception as e:
            log("  production assistant pass 1:", str(e)[:120])

    if not isinstance(spec_data, dict) or not spec_data.get("scenes"):
        return

    unclear = [s for s in spec_data["scenes"] if isinstance(s, dict) and (not s.get("is_clear", True) or s.get("ask_writer"))]
    if unclear:
        log(f"  production assistant asked the Writer to clarify {len(unclear)} scene(s) with concrete visual/action details")
        q_list = [{"scene": s.get("scene"), "question": s.get("ask_writer") or "Add concrete physical actions, props, and character positions"}
                  for s in unclear[:15]]
        writer_prompt = (
            "You are the Story Writer. The Cartoon Production Assistant reviewed your script and needs concrete "
            "visual, prop, and character-movement details for these scenes so the 2.5D cartoon animator knows "
            "exactly what to build and animate (do NOT change spoken dialogue text; enrich `place`, `action`, and "
            "each line's `action` and `image` prompt/people in ENGLISH).\n"
            'Return ONLY JSON: {"updates": [{"scene": 0, "place": "...", "action": "...", '
            '"lines": [{"line": 0, "action": "walks toward the door holding lantern", '
            '"image_prompt": "35-word concrete visual frame description"}]}]}\n'
            f"QUESTIONS FROM PRODUCTION ASSISTANT: {json.dumps(q_list, ensure_ascii=False)}\n"
            f"SCENES: {json.dumps([digest[int(q['scene'])] for q in q_list if isinstance(q.get('scene'), int) and 0 <= q['scene'] < len(digest)], ensure_ascii=False)}"
        )
        for model in gemini_models(key)[:3]:
            try:
                r = requests.post(
                    f"{GEMINI_BASE}/models/{model}:generateContent",
                    headers={"x-goog-api-key": key},
                    json={"contents": [{"parts": [{"text": writer_prompt}]}],
                          "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json", "maxOutputTokens": 24000}},
                    timeout=240,
                )
                if not r.ok:
                    continue
                upd = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                applied = 0
                for u in (upd.get("updates") or []) if isinstance(upd, dict) else []:
                    si = u.get("scene")
                    if not isinstance(si, int) or not (0 <= si < len(scenes)):
                        continue
                    if u.get("place"):
                        scenes[si]["place"] = str(u["place"])[:220]
                    if u.get("action"):
                        scenes[si]["action"] = str(u["action"])[:350]
                    for lu in u.get("lines") or []:
                        li = lu.get("line")
                        if isinstance(li, int) and 0 <= li < len(scenes[si].get("lines") or []):
                            ln_obj = scenes[si]["lines"][li]
                            if lu.get("action"):
                                ln_obj["action"] = str(lu["action"])[:140]
                            if lu.get("image_prompt"):
                                img_d = ln_obj.setdefault("image", {}) if isinstance(ln_obj.get("image"), dict) else {}
                                img_d["prompt"] = str(lu["image_prompt"])[:320]
                                ln_obj["image"] = img_d
                    applied += 1
                if applied:
                    log(f"  writer enriched {applied} scene(s) with exact visual & movement details")
                break
            except Exception as e:
                log("  writer detail enrichment skipped:", str(e)[:120])

    for s_spec in spec_data["scenes"]:
        si = s_spec.get("scene")
        if isinstance(si, int) and 0 <= si < len(scenes):
            scenes[si]["production_spec"] = s_spec
    log(f"  production blueprint ready for {len(scenes)} scene(s) (props, vehicles, staging & movements mapped)")

def continuity_bridges(story, lang):
    """The whole joined story read once more as ONE film: a scene that seems to come from nowhere ('where did this
    come from?') gets a short narrator bridge at its start that ties it to what came before."""
    key = env("GEMINI_API_KEY")
    if MOCK or not key or env("CONTINUITY") == "0":
        return
    rows = []
    for i, sc in enumerate(story.get("scenes") or []):
        ls = [ln for ln in sc.get("lines") or [] if str(ln.get("text", "")).strip()]
        if not ls:
            continue
        rows.append({"n": i, "place": str(sc.get("place", ""))[:80],
                     "starts": str(ls[0].get("en") or ls[0].get("text"))[:160],
                     "ends": str(ls[-1].get("en") or ls[-1].get("text"))[:160]})
    prompt = (f"These are the scenes of ONE {LANGS[lang]['name']} horror audio story, in order (how each starts and "
              "ends). Find every scene that does NOT follow from the scene before it - a sudden new place, time, "
              "person or event the listener cannot place. For each, write ONE short narrator bridge line in "
              f"{LANGS[lang]['name']} (pure Kolkata cholit for Bengali, max 22 words) that ties it naturally to what "
              "came before (time, place, why). ALSO find every scene whose LAST line stops in the middle (an unfinished "
              "sentence, thought or action) and write ONE short closing line for it (same speaker or the narrator). "
              "ALSO find every scene whose TIME does not follow (it jumps ahead, or goes back before the scene "
              "before it): give it a bridge line that makes the time clear and natural. "
              "ALSO, if ONE person is called by two different names in different scenes, add "
              "{\"rename_from\": \"wrong name\", \"rename_to\": \"the name used most\"}. "
              "Answer ONLY JSON: [{\"n\": scene number, \"bridge\": \"line\"} or {\"n\": scene number, "
              "\"close\": \"line\", \"speaker\": \"name or narrator\"}] ([] if everything flows).\n" + json.dumps(rows, ensure_ascii=False))
    for model in (gemini_models(key)[:3] * 2):
        r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                          json={"contents": [{"parts": [{"text": prompt}]}],
                                "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}},
                          timeout=180)
        if not r.ok:
            log(f"  continuity check: {model} {r.status_code}")
            if r.status_code == 503:
                time.sleep(30)                         # Google busy: a short wait, the check matters
            continue
        fixes = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        n = 0
        for fx in fixes if isinstance(fixes, list) else []:
            a_, b_ = str(fx.get("rename_from") or "").strip(), str(fx.get("rename_to") or "").strip()
            if a_ and b_ and a_ != b_ and len(a_) >= 2:   # one person, one name - everywhere
                for sc_ in story.get("scenes") or []:
                    for ln_ in sc_.get("lines") or []:
                        if str(ln_.get("speaker", "")).strip().lower() == a_.lower():
                            ln_["speaker"] = b_
                        for k_ in ("text", "en"):
                            if a_ in str(ln_.get(k_, "")):
                                ln_[k_] = str(ln_[k_]).replace(a_, b_)
                log(f"  continuity check: one name for one person - '{a_}' -> '{b_}'")
                continue
            try:
                sc = story["scenes"][int(fx["n"])]
            except Exception:
                continue
            cl = ""                                    # v103: no added closing lines (they echoed the line before)
            if cl:
                sc.setdefault("lines", []).append({"speaker": str(fx.get("speaker") or "narrator"), "emotion": "eerie",
                                                   "text": cl, "en": ""})
                n += 1
            b = str(fx.get("bridge", "")).strip()
            if b and int(fx["n"]) > 0 and n < 3:
                sc.setdefault("lines", []).insert(0, {"speaker": "narrator", "emotion": "eerie", "text": b, "en": ""})
                n += 1
        log(f"  continuity check: {n} bridge line(s) added")
        return


TRUE_CLAIM_RX = re.compile(
    r"\s*[|·,-]?\s*(?:সত্য(?:ি)?\s*ঘটনা(?:\s*অবলম্বনে)?|বাস্তব\s*ঘটনা|সত্যি\s*কাহিনি|real\s+(?:story|incident|event)s?|"
    r"true\s+(?:story|incident|event)s?|\btrue\b|सच्ची\s*घटना(?:\s*पर\s*आधारित)?)\s*", re.I)
LONG_CLAIM_RX = re.compile(r"\s*[|·,-]?\s*(?:[০-৯0-9]+|এক|দুই|তিন|আট|সারা|সারা\s*রাত)\s*(?:ঘণ্টা(?:র)?|ঘন্টা(?:র)?|hours?|hrs?|"
                           r"घंटे|घंटा)[^|।]*", re.I)


def honest_meta(story, lang, minutes=None):
    """v112 (monetisation: 'misleading metadata' is a top reason Facebook / YouTube refuse a page): the title, the
    second title, the tag line, the thumbnail words and the description may not promise what the video does not
    hold - no 'সত্য ঘটনা / True story' on a story that is not one of YOUR true stories, no '৮ ঘণ্টার...' on a
    22-minute video. Returns how many fields were changed."""
    minutes = float(minutes or LONG_MIN)
    n = 0
    for k in ("title", "title_b", "tagline", "thumbnail_text", "description", "episode_name"):
        v = str(story.get(k) or "")
        if not v:
            continue
        new = v
        if not story.get("true_label"):
            new = TRUE_CLAIM_RX.sub(" ", new)
        if minutes < 55:                              # (a claim of hours on a video under an hour)
            new = LONG_CLAIM_RX.sub(" ", new)
        new = re.sub(r"\s{2,}", " ", re.sub(r"(\s*\|\s*)+", " | ", new))
        new = re.sub(r":\s*\|\s*", ": ", new)
        new = re.sub(r"^[\s.…|·,:;!-]+", "", new).strip(" |·,-")
        if new != v and len(new) >= 4:
            story[k] = new
            n += 1
        elif new != v and k != "title" and not re.sub(r"[\W_]", "", new):
            story[k] = ""                             # (nothing true was left in it)
            n += 1
    if n:
        log(f"  honest titles: {n} field(s) cleaned of claims the video does not hold")
    return n


# v116 (18 Nov 2026: 'every story has the same style and the same examples'): every story gets its OWN set of
# storytelling devices - the ones used least recently - and its own concrete details, invented fresh and checked
# against what our last stories already used.
FRESH_DEVICES = {
    "opening": ["a sound heard in the dark before anything is explained", "a telegram / letter / old diary page read aloud",
                "a phone call at the wrong hour", "a dying person's last words", "an ordinary morning that goes subtly wrong",
                "a child's question nobody can answer", "a police constable writing his report", "a song or lullaby nobody "
                "should know", "the narrator meeting a stranger on a journey", "an object bought cheaply at a market",
                "a wedding / puja day preparation", "a power cut in the middle of something", "a smell that should not be there",
                "an old photograph with one face too many"],
    "telling": ["third-person radio drama", "first person, the one who lived it, years later", "an elderly relative telling "
                "the family on a stormy night", "a doctor / teacher / postman telling his strangest case", "two friends "
                "taking turns to tell what each saw", "a confession told to a priest or a stranger", "a young reporter "
                "investigating, interviewing people"],
    "ghost": ["a ghost who only wants to be remembered", "a spirit bound to an object", "a ghost who repeats its last day",
              "a spirit that imitates the voices of the living", "a guardian spirit misunderstood as evil", "a vengeful "
              "spirit of an old injustice", "a ghost who does not know it is dead", "a folk spirit of Bengal true to its "
              "lore (nishi, shakchunni, brahmadaitya, petni, mechho bhoot, gechho bhoot, ...)", "a presence never seen, only "
              "its effects", "a child spirit looking for its mother"],
    "twist": ["the helper was the ghost all along", "the victim is the one who caused it", "the ghost was protecting them",
              "the narrator himself is part of it", "the real danger was a living person", "the curse was a promise "
              "never kept", "two stories that turn out to be one", "the place, not the ghost, is the trap", "the 'cure' "
              "makes it worse", "a quiet twist in the last line that changes everything before it"],
    "setting": ["a monsoon village", "a winter fog town", "a Kolkata para in the 1970s", "a tea garden in the hills",
                "a river island (char) or ferry ghat", "a rajbari of a fallen zamindar family", "a small-town hospital "
                "night shift", "a railway junction at night", "a Sundarbans fishing village", "a new high-rise flat",
                "a mela / fair ground after closing", "a boarding school", "a coal-belt mining town", "a temple town "
                "during a festival"],
    "fear": ["slow dread - nothing seen until late", "a race against time", "isolation - nobody believes the hero",
             "a family secret coming out", "a puzzle the hero must solve", "a journey that cannot be turned back"],
}


def team_report(story, slot_hour):
    """v116 (your wish: 'keep assistants, each with one job'): our story team - every member is a Gemini assistant
    with ONE job - and what each of them did for THIS story, on Telegram"""
    tm = STATE.get("team") or {}
    fr = STATE.get("fresh") or {}
    w = tm.get("writer")
    rows = [
        f"🔎 গবেষক (Google-এ খোঁজে): " + ("সত্যি ঘটনা পেয়েছে - " + ", ".join(s.get("title") or "" for s in (STATE.get("true_sources") or [])[:2])
                                          if STATE.get("true_sources") else ("লোকবিশ্বাসের তথ্য জোগাড় করেছে" if STATE.get("brief") else "এবার দরকার হয়নি")),
        f"🎨 ধাঁচ-নকশাকার: " + (f"শুরু - {fr.get('opening')}; ভূত - {fr.get('ghost')}" if fr else "আপনার নিজের গল্প, ধাঁচ আপনার"),
    ] + ([f"🎧 নমুনা-সহকারী: '{STATE['style_pick'].get('sample')}' বেছে নিয়েছে - কারণ: {STATE['style_pick'].get('why')}"
          + (f" (+ '{STATE['style_pick']['also']}'-এর কৌশল)" if STATE['style_pick'].get('also') else "")]
         if STATE.get("style_pick") else []) + ([f"🧭 বিষয়-সন্ধানী: {STATE['discovery'].get('report_bn')}"]
         if isinstance(STATE.get("discovery"), dict) and STATE["discovery"].get("report_bn") else []) + [
        f"✍️ লেখক: " + (f"{w[0]}টা দৃশ্য, {w[1]} শব্দ (~{w[2]} মিনিট), এক টানা" if w else "গল্প লিখেছে"),
        f"📝 সম্পাদক: " + (f"পুরো গল্প একবার পড়ে মসৃণ করেছে ({tm['editor']} শব্দ)" if tm.get("editor") else "পড়েছে"),
        f"🔁 পুনরাবৃত্তি-পাহারাদার: {tm.get('repeat') or 0}টা লাইন বাদ / ছোট",
        f"🏁 শেষ-পাহারাদার: " + (f"শেষের পরে {tm['end']}টা বাড়তি লাইন কেটেছে" if tm.get("end") else "শেষের পরে কিছু ছিল না"),
        f"🎧 শ্রোতা-বিচারক: {tm.get('judge') or '-'} / 10",
    ] + ([f"🧑‍🎨 চরিত্র-নকশাকার: " + "; ".join(f"{n} ({', '.join((r.get('evidence') or [])[:4])})"
                                            for n, r in list((story.get("cartoon_cast") or {}).items())[:4]),
          "🔍 কড়া চরিত্র-সহকারী: গল্প থেকে আরও " + str(sum(len(v) for v in (story.get("cartoon_extra") or {}).values()))
          + "টা খুঁটিনাটি; এখনো আঁকা যায় না: " + (", ".join(x for r in (story.get("cartoon_cast") or {}).values()
                                                      for x in (r.get("audit") or {}).get("not_drawn", [])[:2])[:200] or "কিছু নেই")]
         if story.get("cartoon_cast") else []) + list(STATE.get("engine_rows") or []) + [
        f"✅ সত্যতা-পাহারাদার: " + (f"নামে / লেখায় {tm['honest']}টা ভুল দাবি সরিয়েছে" if tm.get("honest") else "সব ঠিক"),
    ]
    title = re.sub(r"\s*\|.*$", "", str(story.get("title") or ""))
    _tg_text(f"📋 গল্পের দল - {SLOT_BN.get(slot_hour, '')}: {title}\n" + "\n".join(rows))
    STATE["team"] = {}


TITLE_GENERIC = {"bengali", "horror", "story", "stories", "real", "bangla", "golpo", "shorts", "the", "and", "of", "from",
                 "পর্ব", "গল্প", "ভূতের", "রাতের", "সেই"}


def overused_title_words(history, last=10, times=3):
    """the words the last titles keep repeating ('অভিশপ্ত' was in 9 of 16 titles by 28 Nov 2026) - YouTube treats a
    channel whose uploads all look alike as repetitive / mass-produced, and viewers stop clicking"""
    titles = [str(h.get("title", "")) for h in history[-last:] if h.get("title")]
    cnt = {}
    for t in titles:
        for w in set(re.findall(r"[ঀ-৿]{3,}|[A-Za-z]{4,}", t.lower())):
            if w not in TITLE_GENERIC and not re.fullmatch(r"[০-৯]+", w):
                cnt[w] = cnt.get(w, 0) + 1
    return [w for w, c in sorted(cnt.items(), key=lambda r: -r[1]) if c >= times][:8]


# 30 Nov 2026 (owner: "features no other channel has"): OUR OWN STORY WORLD - every few stories happen in one
# invented Bengal town with its own people, who come back again and again (like a TV universe). The listeners get
# to know the place, notice its people and the small nods to earlier stories. Never for a 'true story', a classic
# retelling, a folk tale or a series (those keep their own places). UNIVERSE=0 turns it off.
UNIVERSE = {
    "town": "Kuyashapur (কুয়াশাপুর), an invented small town on a river bend in south Bengal - a railway halt, an old "
            "jute mill that closed in 1987, a ferry ghat, a banyan crossroads, a sub-divisional hospital, a rajbari in "
            "ruins, a weekly haat on Thursdays",
    "people": ["Haru-da (হারুদা), who keeps the tea stall at the banyan crossroads and hears every rumour first",
               "Nibaran-babu (নিবারণবাবু), the retired postmaster who keeps a diary of every strange night since 1971",
               "Mrinmoyee-di (মৃন্ময়ীদি), the town library's quiet librarian who knows the old records",
               "Kanai (কানাই), the ferryman who never crosses after the last azan of the evening"],
}
UNIVERSE_CATS = ("gram", "shohor", "jayga", "rail", "hospital", "hostel", "highway", "jongol", "manosik", "digital",
                 "office", "nodi", "biye", "notun")


# 30 Nov 2026 (owner: "the start and the end of every video must NOT be the same - different for every story"):
# the storyteller's door into the story (one line after the hook, before the title) and his goodbye are written
# for THIS story (its place, its night, its fear); the channel's 'follow' line comes only every other video, and
# in turns from several wordings. If Gemini cannot write them, rotating ready lines are used (never one fixed line).
DOORS = {"bn": ["আজ রাতের গল্প...", "এই গল্পটা শুনুন একা, চুপচাপ...", "আলোটা একটু কমিয়ে দিন... গল্পের নাম",
                "এমন রাত আসে বছরে একবার... আজকের গল্প", "কান পেতে শুনুন..."],
         "hi": ["आज रात की कहानी...", "यह कहानी अकेले, चुपचाप सुनिए...", "रोशनी थोड़ी कम कर लीजिए... कहानी का नाम",
                "ऐसी रात साल में एक बार आती है... आज की कहानी", "कान लगाकर सुनिए..."]}
GOODBYES = {"bn": ["আজ রাতে আলো নিভিয়ে ঘুমোবেন না যেন... আবার দেখা হবে, অন্ধকারে।",
                   "জানলাটা বন্ধ আছে তো? ... কাল আবার আসব, নতুন গল্প নিয়ে।",
                   "পেছনে কেউ দাঁড়িয়ে নেই তো? ... শুভরাত্রি।",
                   "কিছু গল্প শেষ হয়, কিছু গল্প সঙ্গে থেকে যায়... আবার দেখা হবে।"],
            "hi": ["आज रात बत्ती बुझाकर मत सोइएगा... फिर मिलेंगे, अंधेरे में।",
                   "खिड़की बंद है ना? ... कल फिर आऊँगा, नई कहानी के साथ।",
                   "पीछे कोई खड़ा तो नहीं? ... शुभ रात्रि।",
                   "कुछ कहानियाँ खत्म होती हैं, कुछ साथ रह जाती हैं... फिर मिलेंगे।"]}
FOLLOWS = {"bn": ["এমন গল্প আরও শুনতে {page} ফলো করে রাখুন।", "পরের গল্প যেন হাতছাড়া না হয় - {page} ফলো করে রাখুন।",
                  "রোজ রাতের গল্পের জন্য {page} সঙ্গে থাকুন।"],
           "hi": ["ऐसी और कहानियों के लिए {page} को फ़ॉलो कर लीजिए।", "अगली कहानी छूट न जाए - {page} को फ़ॉलो कर लीजिए।",
                  "हर रात की कहानी के लिए {page} के साथ रहिए।"]}


def story_door_goodbye(story, lang, history):
    """(door line, goodbye line) of THIS story - written for it, or from the rotating ready lines"""
    n = len(history)
    door, bye = DOORS[lang][n % len(DOORS[lang])], GOODBYES[lang][n % len(GOODBYES[lang])]
    if MOCK or env("VARIED_ENDS") == "0":
        return door, bye
    gist = " ".join(str(story.get(k, "")) for k in ("title", "summary", "setting"))[:600]
    j = _gem_json(
        "A " + ("Bengali" if lang == "bn" else "Hindi") + " horror story video (fiction): " + gist + ". Write two "
        "very short lines for its grave, quiet storyteller (natural spoken " + ("Bengali" if lang == "bn" else "Hindi")
        + ", no spoilers, no 'follow/like/subscribe', no 'true story'): \"door\" - 5-12 words that open THIS night "
        "(its place, weather or hour) right before the title is said; \"goodbye\" - 6-14 words, a quiet goodbye "
        "that belongs ONLY to this story (its place or its fear). Answer ONLY JSON: {\"door\": \"\", \"goodbye\": \"\"}",
        temp=0.9)
    if isinstance(j, dict):
        d_, b_ = str(j.get("door") or "").strip(), str(j.get("goodbye") or "").strip()
        if 6 <= len(d_) <= 120 and not re.search(r"ফলো|सब्सक्राइब|फ़ॉलो|follow|সত্যি ঘটনা|सच्ची", d_, re.I):
            door = d_
        if 8 <= len(b_) <= 150 and not re.search(r"ফলো|सब्सक्राइब|फ़ॉलो|follow|সত্যি ঘটনা|सच्ची", b_, re.I):
            bye = b_
    return door, bye


def narrator_diary(story, cat, lang="bn"):
    """30 Nov 2026 (owner: 'features no other channel has'): 'কথকের ডায়েরি' under every story - one short, TRUE,
    widely documented note about the real folk belief, custom, place or history the story grew from (what a
    shakchunni is in Bengal's folklore, why ferries stop at dusk...). It adds real information to an invented story
    (YouTube / Facebook value original, informative additions). Nothing is invented: unsure = no note. DIARY=0 off."""
    if MOCK or env("DIARY") == "0":
        return ""
    gist = " ".join(str(story.get(k, "")) for k in ("title", "summary", "setting"))[:700]
    j = _gem_json(
        "A Bengali horror story was just written (fiction). Story: " + gist + ". Kind: " + str(cat) + ". Write ONE short "
        "note (2-3 sentences, simple " + ("Bengali" if lang == "bn" else "Hindi") + ") about a REAL, widely documented "
        "folk belief, custom, place type or piece of history of Bengal that this story draws on - phrased as what "
        "tradition / folklore says ('লোকবিশ্বাস অনুযায়ী...'), never claiming ghosts are real, never naming a real living "
        "person, no dates or numbers unless certain. If you are not sure of a true fact, return an empty note. "
        "Answer ONLY JSON: {\"note\": \"...\"}", temp=0.3)
    note = str((j or {}).get("note") or "").strip() if isinstance(j, dict) else ""
    if len(note) < 30:
        return ""
    head = "📔 কথকের ডায়েরি: " if lang == "bn" else "📔 कथावाचक की डायरी: "
    return head + note[:500]


def universe_rule(history, cat, special=None):
    """every 3rd story (of the kinds that may be invented) happens in our own town"""
    if env("UNIVERSE") == "0" or special or cat not in UNIVERSE_CATS:
        return ""
    recent = [h for h in history[-6:] if h.get("title")]
    if any((h.get("fresh") or {}).get("universe") for h in recent[-2:]):
        return ""                                     # (not twice in a row - the world stays a treat)
    if len(history) % 3 and any((h.get("fresh") or {}).get("universe") for h in recent):
        return ""
    before = [str(h.get("title", ""))[:60] for h in history if (h.get("fresh") or {}).get("universe")][-4:]
    if isinstance(STATE.get("fresh"), dict):
        STATE["fresh"]["universe"] = True
    log("  this story happens in our own town (Kuyashapur)")
    return ("\nOUR OWN STORY WORLD (this channel's recurring town): set this story in " + UNIVERSE["town"] + ". "
            "One or two of these townspeople appear as SIDE characters (never the ghost, never the hero, same name and "
            "manner every time): " + "; ".join(UNIVERSE["people"]) + ". "
            + (f"Make ONE small, natural nod to an earlier Kuyashapur story ({'; '.join(before)}) - a single passing "
               "remark, never a retelling. " if before else "")
            + "It is clearly fiction: never call Kuyashapur a real place and never say 'true story'.\n")


def fresh_brief(history, lang):
    """the devices of THIS story (least used recently) + fresh details (invented by Gemini, checked against the last
    stories) -> STATE['fresh_rule'] for the writer, STATE['fresh'] kept in the history"""
    recent = [h.get("fresh") for h in history[-30:] if isinstance(h.get("fresh"), dict)]
    pick = {}
    for k, opts in FRESH_DEVICES.items():
        cnt = {o: sum(1 for r in recent if r.get(k) == o) for o in opts}
        last = {o: max([i for i, r in enumerate(recent) if r.get(k) == o] or [-1]) for o in opts}
        best = sorted(opts, key=lambda o: (cnt[o], last[o], random.random()))
        pick[k] = best[0]
    if env("STORY_SHAPES") != "0":                    # owner 29 Nov: no two stories of the same shape in a row
        cnt_ = {o: sum(1 for r in recent if r.get("shape") == o) for o in STORY_SHAPES}
        last_ = {o: max([i for i, r in enumerate(recent) if r.get("shape") == o] or [-1]) for o in STORY_SHAPES}
        pick["shape"] = sorted(STORY_SHAPES, key=lambda o: (cnt_[o], last_[o], random.random()))[0]
    used_details = [d for r in recent for d in (r.get("details") or [])][-60:]
    old = [str(h.get("title", ""))[:50] for h in history[-20:] if h.get("title")]
    det = None if MOCK else _gem_json(
        f"We tell Bengali ghost stories (Sunday Suspense quality). The next story: setting '{pick['setting']}', ghost "
        f"'{pick['ghost']}', twist '{pick['twist']}'. Invent FIVE fresh, concrete, specific details that belong ONLY to "
        "this story and have never been used before - the small clue object, a sound, a smell, a local custom or "
        "belief, one unusual everyday detail of the place (Bengal, real and believable). NOT any of these (already used): "
        f"{json.dumps(used_details, ensure_ascii=False)}. Our last titles (avoid their ideas too): "
        f"{json.dumps(old, ensure_ascii=False)}. Answer ONLY JSON: {{\"details\": [\"5 short English phrases\"]}}",
        temp=1.0)
    details = [str(x)[:90] for x in ((det or {}).get("details") or [])][:5] if isinstance(det, dict) else []
    pick["details"] = details
    STATE["fresh"] = pick
    STATE["fresh_rule"] = (
        "\nFRESH BRIEF FOR THIS STORY (it must feel NEW - not like our earlier stories): opening device: "
        f"{pick['opening']}; way of telling: {pick['telling']}; the ghost: {pick['ghost']}; the twist: {pick['twist']}; "
        f"setting: {pick['setting']}; kind of fear: {pick['fear']}."
        + (f" Use these fresh details: {'; '.join(details)}." if details else "")
        + " Do NOT reuse the openings, places, ghosts, clues, sounds or sentences of our earlier stories"
        + (f" ({'; '.join(old[:10])})" if old else "") + ". Every story needs at least one thing the listener has "
        "never heard in a ghost story before.\n")
    try:                                              # 28 Nov 2026: the TITLES must not all sound alike either
        over_ = overused_title_words(history)
        if over_:
            STATE["fresh_rule"] += ("TITLE VARIETY: our last titles keep using the same words - in this story's title "
                                    f"(and its YouTube title) do NOT use: {', '.join(over_)}. Name what is NEW in this "
                                    "story instead (its own place, person, object or question).\n")
            log("  title words used too often lately (not in this title): " + ", ".join(over_))
    except Exception:
        pass
    log(f"  fresh brief: opens with '{pick['opening']}', {pick['telling']}, {pick['ghost']}, twist: {pick['twist']}, shape: {pick.get('shape', 'classic')}")
    return pick


def listener_judge(story, lang, pass_mark=7.0):
    """v109: a strict listener (a Sunday Suspense fan) reads the finished story once and scores it - fear, flow
    (one story, nothing patched in), logic, the ending, the language. Below the pass mark, the lines it names as
    weak are rewritten (at most 20, never the plot). The score is noted for your weekly report / Telegram."""
    key = env("GEMINI_API_KEY")
    if MOCK or not key:
        return None
    rows, idx = [], {}
    for i, sc in enumerate(story.get("scenes") or []):
        rows.append(f"--- scene {i}")
        for j, ln in enumerate(sc.get("lines") or []):
            tx = str(ln.get("text", "")).strip()
            if tx:
                rows.append(f"{i}.{j} {ln.get('speaker', 'narrator')}: {extras.strip_tags(tx)[:300]}")
                idx[f"{i}.{j}"] = (i, j)
    ans = _gem_json(
        f"You are a very demanding listener of Bengali radio horror (Sunday Suspense). Read this {LANGS[lang]['name']} "
        "story (scene.line speaker: text) and score it honestly 1-10 on: fear (real dread, not loud words), flow (it "
        "feels like ONE story told by one person - nothing cut out, patched in or jumping), logic (no coincidence, "
        "no lucky find, people act like real people), ending (fair, complete, chilling), language (natural, exact "
        "words). Then list the WEAKEST lines (at most 20) and give for each a better line - the same speaker, the "
        "same plot, max 30 words, "
        + ("pure Kolkata cholit Bengali" if lang == "bn" else "natural Hindi")
        + ". Answer ONLY JSON: {\"scores\": {\"fear\": n, \"flow\": n, \"logic\": n, \"ending\": n, "
        "\"language\": n}, \"overall\": n, \"worst\": \"one sentence: the biggest weakness\", "
        "\"fixes\": [{\"id\": \"scene.line\", \"replace\": \"better line\"}]}\n" + "\n".join(rows),
        temp=0.3, strong=True)
    if not isinstance(ans, dict):
        return None
    try:
        overall = float(ans.get("overall") or 0)
    except (TypeError, ValueError):
        overall = 0.0
    STATE["listener_score"] = overall
    log(f"  listener's score: {overall}/10 {ans.get('scores') or ''} - {str(ans.get('worst') or '')[:120]}")
    if overall >= pass_mark:
        return overall
    n = 0
    for fx in (ans.get("fixes") or [])[:20]:
        if isinstance(fx, dict) and fx.get("id") in idx and str(fx.get("replace", "")).strip():
            new = str(fx["replace"]).strip()
            if 2 <= len(new.split()) <= 34 and not re.search(r"[A-Za-z]{4,}", new):
                i, j = idx[fx["id"]]
                ln = story["scenes"][i]["lines"][j]
                ln["text"], ln["en"] = new, ""
                ln.pop("voice_text", None)
                n += 1
    log(f"  the listener found the story weak ({overall}/10) - {n} weak line(s) rewritten")
    return overall


def line_flow_check(story, lang):
    """v89: the joined story read LINE BY LINE as one film (the scene check only sees how scenes start and end):
    an answer that does not answer, a line that comes from nowhere, someone who knows what he cannot know, a thing
    or person used before it was introduced, a dead or absent person speaking, a fact that contradicts an earlier
    one - each is mended with ONE changed line or ONE added line, so nothing feels cut or patched together."""
    key = env("GEMINI_API_KEY")
    if MOCK or not key or env("LINE_FLOW") == "0":
        return 0
    rows, idx = [], {}
    for i, sc in enumerate(story.get("scenes") or []):
        rows.append(f"--- scene {i} ({str(sc.get('place', ''))[:60]})")
        for j, ln in enumerate(sc.get("lines") or []):
            tx = str(ln.get("text", "")).strip()
            if tx:
                rows.append(f"{i}.{j} {ln.get('speaker', 'narrator')}: {extras.strip_tags(tx)[:300]}")
                idx[f"{i}.{j}"] = (i, j)
    prompt = (f"This is ONE {LANGS[lang]['name']} horror audio story, line by line ('scene.line speaker: text'). "
              "Read it like a strict film editor. Find ONLY real breaks in the flow: (1) a reply that does not fit "
              "the line before it; (2) a line or event that comes from nowhere; (3) a person who knows something he "
              "was never told; (4) a person, object or place used before it was introduced; (5) a dead or absent "
              "person speaking; (6) a fact that contradicts an earlier line; (7) the same thing told twice (anywhere in the "
              "story, also in other words - replace the later one with something NEW that moves the story on); "
              "(8) an abrupt jump - a scene that ends without its consequence, or a time/place change nobody says "
              "aloud; (9) a FLAT, weak line at a tense moment (a plain report where the listener should feel the "
              "fear) - make it sharp, concrete and frightening; (10) a scene that loses tension (people just talk "
              "about what we already know); (11) a word or phrase that makes no sense in real Bengali / Hindi, or a "
              "loud, overwritten line (piles of adjectives, shouting) - say it plainly and exactly; (12) a lucky "
              "find or a rule nobody mentioned before that solves things - fix it where it is set up; (13) a line "
              "that only says again what the line before said - DELETE it. "
              "Mend each with the SMALLEST change: replace that one line, delete it, or (only when something is "
              "truly missing) add ONE short line after a given line. "
              f"New text in {LANGS[lang]['name']} (pure Kolkata cholit for Bengali), the same speaker's way of "
              "talking, max 25 words, no English, no sound tags. At most 18 fixes; [] if the story flows. "
              "Answer ONLY JSON: [{\"id\": \"scene.line\", \"replace\": \"new text\"} or {\"delete\": \"scene.line\"} or "
              "{\"after\": \"scene.line\", \"speaker\": \"name or narrator\", \"insert\": \"new line\"}]\n"
              + "\n".join(rows))
    fixes = None
    for model in (gemini_models(key)[:3] + extras.helper_models(key)[:3]):
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}},
                              timeout=240)
        except Exception:
            continue
        if not r.ok:
            log(f"  line-by-line check: {model} {r.status_code}")
            if r.status_code == 503:
                time.sleep(20)
            continue
        fixes = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        break
    if not isinstance(fixes, list):
        return 0
    names = {str(ln.get("speaker", "")).strip().lower() for sc in story["scenes"] for ln in sc.get("lines") or []}
    inserts, deletes, n = [], set(), 0
    for fx in fixes[:18]:
        if not isinstance(fx, dict):
            continue
        if fx.get("delete") in idx:                   # v103: a line that only repeats - out (never a whole scene)
            i, j = idx[fx["delete"]]
            if sum(1 for q in story["scenes"][i]["lines"] if str(q.get("text", "")).strip()) > 1:
                deletes.add((i, j))
            continue
        if fx.get("id") in idx and str(fx.get("replace", "")).strip():
            i, j = idx[fx["id"]]
            new = str(fx["replace"]).strip()
            if 2 <= len(new.split()) <= 30 and not re.search(r"[A-Za-z]{4,}", new):
                story["scenes"][i]["lines"][j]["text"] = new
                story["scenes"][i]["lines"][j]["en"] = ""
                n += 1
        elif fx.get("after") in idx and str(fx.get("insert", "")).strip():
            new = str(fx["insert"]).strip()
            spk = str(fx.get("speaker") or "narrator").strip()
            if spk.lower() not in names:
                spk = "narrator"
            i0, j0 = idx[fx["after"]]
            prev_ = str(story["scenes"][i0]["lines"][j0].get("text", ""))
            # (v103: an added line must be a whole sentence of its own and must not echo the line before)
            if 5 <= len(new.split()) <= 30 and not re.search(r"[A-Za-z]{4,}", new) and not same_said(new, prev_):
                inserts.append((idx[fx["after"]], {"speaker": spk, "emotion": "normal", "text": new, "en": ""}))
    for (i, j), ln in sorted(inserts, key=lambda z: z[0], reverse=True):   # from the end, so the numbers stay right
        story["scenes"][i]["lines"].insert(j + 1, ln)
        n += 1
    for i, j in sorted(deletes, reverse=True):
        if (i, j) not in {a for a, _l in inserts}:
            j2 = j + sum(1 for (a, b), _l in inserts if a == i and b < j)
            story["scenes"][i]["lines"][j2]["text"] = ""          # (cleaned away with the empty lines below)
            n += 1
    for sc_ in story["scenes"]:
        sc_["lines"] = [q for q in sc_.get("lines") or [] if str(q.get("text", "")).strip()]
    log(f"  line-by-line check: {n} place(s) mended so every line follows the one before")
    return n


def ensure_ending(story, lang, cut_short=False):
    """The story must END: the mystery explained, every person's fate told, a last chilling line. The written
    ending is read once more; if it stops in the middle (a cliffhanger, an unexplained ghost, a chapter that
    failed), a closing passage is written from the same people and threads and added to the last scene."""
    key = env("GEMINI_API_KEY")
    if MOCK or not key or env("ENDING_CHECK") == "0" or not story.get("scenes"):
        return
    names = [str(c.get("name")) for c in story.get("characters") or [] if isinstance(c, dict) and c.get("name")]
    tail = []
    for sc in story["scenes"][-3:]:
        for ln in sc.get("lines") or []:
            if str(ln.get("text", "")).strip():
                tail.append(f"{ln.get('speaker', 'narrator')}: {ln.get('en') or ln.get('text')}"[:220])
    prompt = (f"A {LANGS[lang]['name']} horror audio story. What happened (by chapter):\n{story.get('summary', '')}\n\n"
              "Its LAST lines:\n" + "\n".join(tail[-30:]) + "\n\n"
              + ("The writing STOPPED before the ending. " if cut_short else "")
              + "Does the story END completely - the mystery explained, the ghost's reason clear, what became of every "
              "main person told, a final chilling line - with nothing left hanging? If YES answer {\"complete\": true}. "
              "If NOT, write ONLY the missing closing as a continuation of exactly these last lines (never retell, repeat "
              "or add any earlier event or scene): 6-12 lines, mostly "
              f"dialogue, the same people ({', '.join(names[:8])}) and ONLY threads that already exist - no new "
              "person, no new event. Then the narrator's resolution and one last chilling line. "
              f"Lines in {LANGS[lang]['name']} (Bengali: pure Kolkata cholit). Answer ONLY JSON: "
              "{\"complete\": false, \"lines\": [{\"speaker\": name or \"narrator\", \"emotion\": one word, "
              "\"text\": line, \"en\": english}], \"ending_line\": last chilling line (NOT also one of the lines)}")
    for model in gemini_models(key)[:2]:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"}},
                              timeout=180)
        except Exception as e:
            log("  ending check:", str(e)[:100])
            continue
        if not r.ok:
            log(f"  ending check: {model} {r.status_code}")
            continue
        try:
            ans = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception:
            continue
        if not isinstance(ans, dict):
            continue
        if ans.get("complete") is True and not cut_short:
            log("  ending check: the story ends completely")
            return
        add = [ln for ln in ans.get("lines") or [] if isinstance(ln, dict) and str(ln.get("text", "")).strip()]
        if add:
            story["scenes"][-1].setdefault("lines", []).extend(add)
            if str(ans.get("ending_line", "")).strip():
                story["ending_line"] = str(ans["ending_line"]).strip()
            log(f"  ending check: the ending was missing - {len(add)} closing lines added")
        return


def _gem_text_keys():
    """All configured Gemini text keys (GEMINI_API_KEY + GEMINI_API_KEY_2..4)."""
    return list(dict.fromkeys(
        k for k in (
            env("GEMINI_API_KEY"), env("GEMINI_API_KEY_2"),
            env("GEMINI_API_KEY_3"), env("GEMINI_API_KEY_4"),
        ) if k
    ))


def _gem_call(prompt, json_mode=False, temp=0.9, max_tokens=60000, rounds=2):
    """one request to the strong Gemini writing models, rotating keys & models when busy / 429; text or None"""
    keys = _gem_text_keys()
    if MOCK or not keys:
        return None
    gen = {"temperature": temp, "maxOutputTokens": max_tokens}
    if json_mode:
        gen["responseMimeType"] = "application/json"
    for rnd in range(rounds):
        for key in keys:
            for model in gemini_models(key)[:4]:
                if model in TEXT_DAY_OUT:
                    continue
                try:
                    r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                                      json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen},
                                      timeout=420)
                    if not r.ok:
                        log(f"  writer: {model} {r.status_code}")
                        continue
                    parts_ = r.json()["candidates"][0]["content"]["parts"]
                    txt = "".join(p_.get("text", "") for p_ in parts_ if not p_.get("thought"))
                    if txt.strip():
                        return txt
                except Exception as e:
                    log(f"  writer: {model} {str(e)[:100]}")
        if rnd + 1 < rounds:
            time.sleep(60)
    return None


SCRIPT_FORMAT = """
WRITE THE STORY AS A PLAIN SCRIPT (no JSON), exactly in this form:
TITLE: <the title>
### SCENE | <ENGLISH: where we are, time of day, light> | <mood: one of {moods}>
narrator: <words>
<Character name in English letters>: <words>
...
### SCENE | ...
Rules of the form: one spoken line per row; the speaker is "narrator" or a character's name in English letters
(always the same spelling for one person); only the spoken words after the colon - no stage directions, no
brackets, no English inside the spoken words; 4-8 lines per scene. Write the WHOLE story from its first line to its
last line in one go, as ONE author telling ONE story - every scene growing out of the one before."""


def _parse_script(txt):
    """'### SCENE | place | mood' + 'speaker: words' rows -> (title, [scene dicts])"""
    title, scenes, cur = "", [], None
    for raw in str(txt or "").splitlines():
        row = raw.strip().strip("*").strip()
        if not row:
            continue
        if row.upper().startswith("TITLE:"):
            title = row.split(":", 1)[1].strip()
            continue
        if row.startswith("###"):
            bits = [b.strip() for b in row.lstrip("#").split("|")]
            cur = {"place": bits[1] if len(bits) > 1 else "", "mood": (bits[2] if len(bits) > 2 else "creepy").lower(),
                   "lines": []}
            scenes.append(cur)
            continue
        m = re.match(r"^([A-Za-z][A-Za-z .'-]{0,40}|narrator|Narrator)\s*:\s*(.+)$", row)
        if not m:
            if cur and cur["lines"] and re.search(r"[ঀ-৿ऀ-ॿ]", row):      # a line that went on to the next row
                cur["lines"][-1]["text"] += " " + row
            continue
        if cur is None:
            cur = {"place": "", "mood": "creepy", "lines": []}
            scenes.append(cur)
        spk = m.group(1).strip()
        cur["lines"].append({"speaker": "narrator" if spk.lower() == "narrator" else spk, "text": m.group(2).strip()})
    scenes = [s for s in scenes if s["lines"]]
    return title, scenes


def _script_text(title, scenes):
    out = [f"TITLE: {title}"]
    for s in scenes:
        out.append(f"### SCENE | {s.get('place', '')} | {s.get('mood', 'creepy')}")
        out += [f"{ln['speaker']}: {ln['text']}" for ln in s["lines"]]
    return "\n".join(out)


def _words(scenes):
    return sum(len(str(ln.get("text", "")).split()) for s in scenes for ln in s.get("lines") or [])


def story_has_ended(title, scenes, lang):
    """has this script already reached its ending (climax, truth told, resolution)? - Gemini reads it"""
    ans = _gem_json(f"Here is a {LANGS[lang]['name']} horror script. Has the story already reached its ENDING - the "
                    "climax, the mystery explained and what became of the people? Answer ONLY JSON: {\"ended\": true or "
                    "false}\n\n" + _script_text(title, scenes)[-12000:], temp=0.1)
    ended = bool(isinstance(ans, dict) and ans.get("ended"))
    if ended:
        log("  the story has already ended - nothing is added after its ending")
    return ended


def same_ending(a, b):
    """the last lines of two versions of a script tell the same ending (an editor may polish words, not change it)"""
    from difflib import SequenceMatcher
    tail = lambda sc: _said_key(" ".join(str(ln.get("text", "")) for s in sc[-2:] for ln in s.get("lines") or []))
    ta, tb = tail(a), tail(b)
    return bool(ta and tb) and (SequenceMatcher(None, ta, tb, autojunk=False).ratio() >= 0.35
                                or SequenceMatcher(None, ta[-200:], tb[-200:], autojunk=False).ratio() >= 0.35)


def repeat_idea_check(story, lang):
    """v113 (18 Nov 2026: 'it says the same thing again and again'): the word-for-word check only catches a sentence
    repeated almost exactly. Here Gemini reads the whole story and names every line that only says AGAIN what was
    already said before - the same fact, the same fear, the same description, the same warning, the same call -
    in other words. Those lines go (a line with something new in it is rewritten without the repeated part).
    Returns how many lines changed."""
    if MOCK or not env("GEMINI_API_KEY"):
        return 0
    rows, idx = [], {}
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            tx = str(ln.get("text", "")).strip()
            if tx:
                rows.append(f"{i}.{j} {ln.get('speaker', 'narrator')}: {extras.strip_tags(tx)[:260]}")
                idx[f"{i}.{j}"] = (i, j)
    ans = _gem_json(
        f"Read this {LANGS[lang]['name']} horror story (scene.line speaker: text) like a listener who gets bored when "
        "something is said twice. Find EVERY line that repeats what the listener has ALREADY heard earlier in the story "
        "- the same fact, the same warning, the same description of the ghost or the place, the same fear, the same "
        "question, the same name called again and again, the narrator telling what a character just said - even when "
        "the words are different. For each: if the whole line is a repeat, delete it; if only part of it is, give the "
        "line again without the repeated part. Never touch the first time something is said, and never a line that "
        "moves the story on. Answer ONLY JSON: [{\"id\": \"scene.line\", \"delete\": true} or {\"id\": "
        "\"scene.line\", \"replace\": \"the line without the repeat\"}] ([] if nothing is repeated)\n"
        + "\n".join(rows), temp=0.2, strong=True)
    if not isinstance(ans, list):
        return 0
    n, dels = 0, set()
    for fx in ans[:40]:
        if not isinstance(fx, dict) or fx.get("id") not in idx:
            continue
        i, j = idx[fx["id"]]
        ln = story["scenes"][i]["lines"][j]
        if fx.get("delete"):
            if sum(1 for q in story["scenes"][i]["lines"] if str(q.get("text", "")).strip()) > 1:
                dels.add((i, j))
        elif str(fx.get("replace", "")).strip():
            new = str(fx["replace"]).strip()
            if 2 <= len(new.split()) < len(str(ln.get("text", "")).split()) and not re.search(r"[A-Za-z]{4,}", new):
                ln["text"], ln["en"] = new, ""
                ln.pop("voice_text", None)
                n += 1
    for i, j in sorted(dels, reverse=True):
        story["scenes"][i]["lines"].pop(j)
        n += 1
    if n:
        log(f"  repeats in other words: {n} line(s) taken out or shortened ({len(dels)} deleted)")
    return n


def trim_after_ending(story, lang):
    """v113: Gemini names the line where the story REALLY ends (its resolution and its last chilling line). Whatever
    comes after it - a second ending, a new event, an extra little story - is cut. Returns how many lines went."""
    if MOCK or not env("GEMINI_API_KEY"):
        return 0
    rows, ids = [], []
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            if str(ln.get("text", "")).strip():
                rows.append(f"{i}.{j} {ln.get('speaker', 'narrator')}: {extras.strip_tags(str(ln['text']))[:200]}")
                ids.append((i, j))
    if len(ids) < 20:
        return 0
    ans = _gem_json(f"This is ONE {LANGS[lang]['name']} horror story, line by line ('scene.line speaker: text'). Find "
                    "the line where the story REALLY ends: after its climax, the truth and the resolution, its last "
                    "chilling line. If after that line the story goes on with something new - another ending, a new "
                    "event, a new night, a new victim, an extra story - give that ending line's id; if the story simply "
                    "ends at its last line, give the last line's id. Answer ONLY JSON: {\"end\": \"scene.line\", "
                    "\"extra_after\": true or false}\n" + "\n".join(rows[-260:]), temp=0.1, strong=True)
    try:
        ei, ej = (int(x) for x in str((ans or {}).get("end", "")).split("."))
    except Exception:
        return 0
    if not (ans or {}).get("extra_after") or (ei, ej) not in ids:
        return 0
    k = ids.index((ei, ej))
    cut = len(ids) - 1 - k
    if cut <= 0 or cut > len(ids) * 0.35:             # (never more than a third - that would be a wrong answer)
        return 0
    sc = story["scenes"]
    sc[ei]["lines"] = sc[ei]["lines"][:ej + 1]
    story["scenes"] = sc[:ei + 1]
    log(f"  the story ended at {ei}.{ej} - {cut} line(s) after its real ending cut (no second ending, no extra story)")
    return cut


def write_whole_story(lang, theme, history, fmt, extra_rules, classic=False, ending="resolve", opening="start", part=0):
    """v109 (16-17 Nov 2026: 'it does not feel like one story - bits cut from here and there and joined'): the story
    is written by ONE author in ONE go as a plain script - not chapter by chapter, not as a big JSON in which the
    writing drowns in picture and sound fields. One editor then reads the WHOLE script once. Only after that are
    the pictures, sounds and voices planned - with the words fixed, nothing in the story is changed by that step."""
    L = LANGS[lang]
    sc = length_scale()
    STATE["len_scale"] = sc
    wpm = 120 * sc
    target = int(LONG_MIN * wpm)
    base = make_story(lang, theme, history, fmt=fmt, part=0, prev=None, extra_rules=extra_rules, prompt_only=True,
                      length=(f"- LENGTH (owner, 28 Nov 2026): exactly as long as THIS story needs to be told well - "
                              f"and NO longer than about {int(LONG_MIN)} minutes ({target} spoken words at the most; "
                              f"never under about {int(story_floor_min())} minutes). NO padding: no filler talk, no "
                              "repeated scares, no retelling what the listener already knows, no scene that does not "
                              "move the story. A tight 12-minute story is better than a stretched 20-minute one."))
    rules = base.split("Return ONLY JSON with exactly these keys:")[0]
    if opening == "recap":
        rules += ("\nThis is a NEW PART of a series: the narrator opens with a short recap (3-4 lines) of where the last "
                  "part ended, then the story goes on from that exact moment.")
    rules += ("\nTHE ENDING: " + ("this part stops at its big turning point on a strong cliffhanger - the mystery is "
                                   "NOT solved yet." if ending == "cliffhanger" else
                                   "the climax, ONE fair twist, a calm resolution that explains everything and what "
                                   "became of every person, then one quiet chilling last line."))
    fmt_rule = SCRIPT_FORMAT.replace("{moods}", ", ".join(MOODS))
    txt = _gem_call(rules + fmt_rule, temp=1.0)
    if txt and re.search(r'"unknown"\s*:\s*true|^\s*UNKNOWN', txt[:400], re.I):
        raise ClassicUnknown()
    title, scenes = _parse_script(txt)
    if not scenes:
        raise RuntimeError("the whole-story writer gave no script")
    log(f"Whole story written in one go: {len(scenes)} scenes, {_words(scenes)} words (target {target})")
    tries = 0
    # v113 (17-18 Nov: 'the story ends, then ANOTHER story is pushed on to make it long'): the author goes on ONLY
    # when the story has really not reached its end. A finished story that is too short is made fuller INSIDE its
    # own scenes - never with new events after the ending.
    floor_w = int(story_floor_min() * wpm)
    while _words(scenes) < floor_w and tries < 2:   # (28 Nov 2026: only an UNFINISHED story goes on - no padding)
        tries += 1
        if story_has_ended(title, scenes, lang):
            break
        more = _gem_call(rules + fmt_rule + "\n\nTHE STORY SO FAR (already written - do NOT repeat or rewrite it):\n"
                         + _script_text(title, scenes) + "\n\nThe story above has NOT reached its ending yet. Continue "
                         "it from its very last line to its ONE ending (the climax, the truth, the resolution, one last "
                         "chilling line) and stop there - no new story, no new night or new victim after the ending. "
                         "Same form (start with '### SCENE').", temp=0.9)
        if not more or more.strip().upper().startswith("DONE"):
            break
        _t2, add = _parse_script(more)
        if not add:
            break
        scenes += add
        log(f"  the story went on to its end: now {len(scenes)} scenes, {_words(scenes)} words")
    if _words(scenes) < target * 0.8 and env("DEEPEN") == "1":   # (28 Nov 2026: OFF - the owner wants no stretching)
        deep = _gem_call(
            f"Here is a complete {L['name']} horror script that is too SHORT for a {int(LONG_MIN)}-minute audio story "
            f"(about {target} spoken words are needed, it has {_words(scenes)}). Make it about {target} words by living "
            "its EXISTING scenes more fully - more real conversation, doubt, small exact details, the slow build of "
            "dread inside each moment. Keep EXACTLY the same events, people, order and the same ending; add NOTHING "
            "after the ending and no new event, night or victim. Return the whole script in the same form "
            "(TITLE:, ### SCENE | place | mood, speaker: words) and nothing else.\n\n" + _script_text(title, scenes),
            temp=0.7)
        t3, sc3 = _parse_script(deep)
        if sc3 and _words(sc3) > _words(scenes) * 1.1 and same_ending(scenes, sc3):
            log(f"  the story made fuller inside its own scenes: {_words(scenes)} -> {_words(sc3)} words")
            title, scenes = (t3 or title), sc3
    if _words(scenes) < floor_w * 0.85:
        raise RuntimeError(f"whole story too short ({_words(scenes)} words)")
    if _words(scenes) > target * 1.15:
        log(f"  NOTE: the story is longer than the {int(LONG_MIN)}-minute maximum ({_words(scenes)} words for {target})")
    # ONE editor reads the WHOLE script once (plain text: the editor works on the story, not on JSON fields)
    if env("EDITOR") != "0":
        ed = _gem_call(
            f"You are the chief editor of the best Bengali radio-horror show (Sunday Suspense quality). Here is ONE "
            f"complete {L['name']} horror script. Read it as a listener, from the first line to the last, and make it "
            "ONE seamless story: every scene must grow out of the one before (cause and effect, or a clear spoken "
            "bridge of time and place); nothing may feel cut out or patched in; no sentence or event is said twice; "
            "no coincidence or lucky find solves anything (whatever matters at the end is set up earlier); every person "
            "acts like a real person; plain, exact, natural "
            + ("Kolkata cholit Bengali" if lang == "bn" else "Hindi")
            + " - quiet and precise is more frightening than loud. Keep the same people, names, plot, scenes and "
            "about the same length (never shorter). Return the WHOLE improved script in EXACTLY the same form "
            "(TITLE:, ### SCENE | place | mood, speaker: words) and nothing else.\n\n" + _script_text(title, scenes),
            temp=0.6)
        t2, sc2 = _parse_script(ed)
        if sc2 and _words(sc2) >= _words(scenes) * 0.88 and len(sc2) >= len(scenes) * 0.7 and same_ending(scenes, sc2):
            log(f"  the editor read the whole story once: {_words(scenes)} -> {_words(sc2)} words")
            STATE.setdefault("team", {})["editor"] = f"{_words(scenes)} -> {_words(sc2)}"
            title, scenes = (t2 or title), sc2
        else:
            log("  the editor's version was incomplete - the author's version stays")
    # THE PLAN FOR PICTURES / SOUNDS / VOICES - the words are fixed (each line keeps its id)
    tmpl = "Return ONLY JSON with exactly these keys:" + base.split("Return ONLY JSON with exactly these keys:")[1]
    script = _script_text(title, scenes)
    top = None
    for _ in range(2):
        top = extras.load_json_loose(_gem_call(
            "Here is a FINISHED " + L["name"] + " horror script. Do NOT change, add or remove any story line.\n" + script
            + "\n\nFill in everything ELSE for this exact story. " + tmpl
            + "\nIMPORTANT: leave \"scenes\" OUT of your answer (the scenes are done separately) and use \"title\": "
            + json.dumps(title, ensure_ascii=False) + ". Every speaking person of the script must be in \"characters\" "
            "with exactly the name used in the script.", json_mode=True, temp=0.5) or "{}")
        if isinstance(top, dict) and top.get("characters"):
            break
    if isinstance(top, dict) and top.get("unknown"):
        raise ClassicUnknown()
    if not isinstance(top, dict) or not top.get("characters"):
        raise RuntimeError("no story details for the whole script")
    story = dict(top)
    story["title"] = story.get("title") or title
    line_keys = ("en", "emotion", "delivery", "voice_text", "sfx", "jump_scare", "ghost_laugh", "image", "action")
    scene_keys = ("follows_from", "characters", "action", "place", "mood", "ambience", "chapter")
    step = 8
    out_scenes = []
    for a in range(0, len(scenes), step):
        chunk = [{"n": a + i + 1, "lines": [{"id": f"{a + i}.{j}", "speaker": ln["speaker"], "text": ln["text"]}
                                            for j, ln in enumerate(s["lines"])]} for i, s in enumerate(scenes[a:a + step])]
        meta = None
        for _ in range(2):
            meta = extras.load_json_loose(_gem_call(
                "A finished " + L["name"] + " horror script (for context):\n" + script + "\n\nFor the scenes below, "
                "fill in the scene and line fields of this format (copy each line's \"id\" exactly; never change, add "
                "or remove a line; \"voice_text\" = the same words + at most 2 sound tags):\n"
                + tmpl.split('"scenes": [')[1].split(' "ending_line"')[0]
                + "\nEvery scene object also has \"chapter\": \"2-4 word " + L["name"] + " chapter name\".\n"
                "Answer ONLY JSON: {\"scenes\": [...the same scenes, in order, each with its \"lines\" (each with its "
                "\"id\")]}\nSCENES:\n" + json.dumps(chunk, ensure_ascii=False), json_mode=True, temp=0.5) or "{}")
            if isinstance(meta, dict) and meta.get("scenes"):
                break
        got = {}
        for ms in (meta or {}).get("scenes") or [] if isinstance(meta, dict) else []:
            for ml in ms.get("lines") or []:
                if isinstance(ml, dict) and ml.get("id"):
                    got[str(ml["id"])] = (ms, ml)
        for i, s in enumerate(scenes[a:a + step]):
            si = a + i
            new_s = {"place": s.get("place", ""), "mood": s.get("mood", "creepy"), "lines": []}
            ms0 = next((got[f"{si}.{j}"][0] for j in range(len(s["lines"])) if f"{si}.{j}" in got), {})
            for k_ in scene_keys:
                if ms0.get(k_) not in (None, "", []):
                    new_s[k_] = ms0[k_]
            new_s["mood"] = new_s.get("mood") if new_s.get("mood") in MOODS else "creepy"
            for j, ln in enumerate(s["lines"]):
                ml = got.get(f"{si}.{j}", ({}, {}))[1]
                nl = {"speaker": ln["speaker"], "text": ln["text"]}      # THE WORDS STAY THE AUTHOR'S
                for k_ in line_keys:
                    if ml.get(k_) not in (None, "", []):
                        nl[k_] = ml[k_]
                if nl.get("voice_text") and _said_key(nl["voice_text"]) != _said_key(ln["text"]):
                    nl.pop("voice_text")              # (different words in the voice: never)
                new_s["lines"].append(nl)
            out_scenes.append(new_s)
        log(f"  pictures and sounds planned for scenes {a + 1}-{min(len(scenes), a + step)}")
    story["scenes"] = out_scenes
    story.setdefault("summary", str(story.get("description") or "")[:600])
    names = {str(c.get("name", "")).lower() for c in story.get("characters") or [] if isinstance(c, dict)}
    for s in story["scenes"]:                         # a speaker the details forgot: the storyteller's voice
        for ln in s["lines"]:
            if ln["speaker"] != "narrator" and ln["speaker"].lower() not in names:
                first = ln["speaker"].split()[0].lower()
                match = next((c["name"] for c in story["characters"] if str(c.get("name", "")).split()[0].lower() == first), None)
                ln["speaker"] = match or "narrator"
    try:
        fix_language(story, lang)
    except Exception as e:
        log("  language check skipped:", str(e)[:120])
    if ending == "resolve":
        try:
            ensure_ending(story, lang)
        except Exception as e:
            log("  ending check skipped:", str(e)[:120])
    try:
        line_flow_check(story, lang)
    except Exception as e:
        log("  line-by-line check skipped:", str(e)[:120])
    STATE.setdefault("team", {})["writer"] = (len(story["scenes"]), _words(story["scenes"]), round(_words(story["scenes"]) / wpm))
    log(f"WHOLE STORY: {len(story['scenes'])} scenes, {_words(story['scenes'])} words (~{_words(story['scenes']) / wpm:.0f} "
        "minutes), written in one piece")
    return story


def write_long_story(lang, theme, history, fmt, extra_rules, classic=False, ending="resolve", opening="start", part=0):
    """ONE long story (about LONG_MIN minutes) written chapter by chapter from the master outline, each chapter
    continuing exactly where the last one stopped and checked by the editor, then joined into one script.
    v109: first it is written in ONE piece (write_whole_story); the chapters are only the fallback."""
    if env("ONE_PASS") != "0" and not MOCK:
        try:
            return write_whole_story(lang, theme, history, fmt, extra_rules, classic=classic, ending=ending,
                                     opening=opening, part=part)
        except ClassicUnknown:
            raise
        except Exception as e:
            log("  whole-story writing failed - chapter by chapter instead:", str(e)[:200])
    # TWO halves (not 4-5 small chapters): every join is a place where a story can lose its thread, so a ~22-minute
    # story is written as two big halves - the first ends on the midpoint cliffhanger, the second finishes it
    n_ch = 2 if LONG_MIN <= 26 else max(2, round(LONG_MIN / 11))
    sc = length_scale()                               # learned from OUR real videos (see learn_length)
    STATE["len_scale"] = sc
    STATE.pop("short_plan", None)
    wpm = 120 * sc                                    # script words that make one minute of the finished video
    words_per = int(LONG_MIN * wpm / n_ch)
    need = int(float(env("MIN_LONG_MINUTES") or story_floor_min()) * wpm)   # (28 Nov 2026: a floor, not a target)
    sc_lo, sc_hi = max(6, round(words_per / 70)), max(8, round(words_per / 48))   # scenes per chapter
    max_ch = n_ch + 3
    # THE PLAN DECIDES THE ORDER: the outline's beats are shared out between the chapters in advance - chapter 1
    # tells beats 1-5, chapter 2 beats 6-10 ... - so nothing is told too early, nothing is skipped and nothing is
    # pushed to the end. (Without this, a weak model 'forgot' beats and they were crammed into the last chapter.)
    try:
        allb = plan_load(STATE.get("outline")).get("beats") or []
        if part and any(isinstance(b, dict) and b.get("part") for b in allb):     # a series: only THIS part's beats
            allb = [b for b in allb if not isinstance(b, dict) or str(b.get("part", part)) == str(part)]
        beats = []
        for b in allb:
            if isinstance(b, dict):
                t = str(b.get("what_happens") or b.get("beat") or b.get("text") or "").strip()
                if b.get("because"):                  # the cause keeps every beat tied to the one before
                    t += f" (because: {str(b['because'])[:160]})"
                if b.get("decision"):
                    t += f" (decision: {b['decision']}; follow-up: {b.get('follow_up', '')})"
                if b.get("new_fear"):
                    t += f" (new fear: {b['new_fear']})"
                beats.append(t[:600])
            else:
                beats.append(str(b)[:600])
    except Exception:
        beats = []
    if len(beats) >= n_ch * 2:
        max_ch = n_ch
        share = [beats[round(i * len(beats) / n_ch):round((i + 1) * len(beats) / n_ch)] for i in range(n_ch)]
        ends = [round((i + 1) * len(beats) / n_ch) for i in range(n_ch)]
        starts = [round(i * len(beats) / n_ch) for i in range(n_ch)]
        log(f"  the plan's {len(beats)} beats shared out over {n_ch} chapters")
    else:
        # no plan at all (Google refused every model): only TWO chapters - a shorter story that holds together
        # is far better than a long one whose chapters wander off on their own
        share, starts, ends = [], [], []
        n_ch, max_ch = 2, 3                           # (a 3rd chapter only if the first ones came out too short)
        words_per = int(LONG_MIN * wpm / 2)
        log("  no story plan today - writing the story in 2 chapters so it stays in one piece")
    full_outline = STATE.get("outline") or ""

    def outline_for(k, final):
        """What a chapter may SEE of the plan: never the twist, the solution or the beats of later chapters
        before the last chapter - a writer who knows the ending tends to tell it at once (part 2 'ended' in
        its first 5 minutes and then started again)."""
        if final or not full_outline:
            return full_outline
        pl = plan_load(full_outline)
        if not pl:
            return full_outline
        for key_ in ("twist", "resolution", "last_line"):
            pl.pop(key_, None)
        bl = pl.get("beats") or []
        if part and any(isinstance(b, dict) and b.get("part") for b in bl):
            bl = [b for b in bl if not isinstance(b, dict) or str(b.get("part", part)) == str(part)]
        if ends and k - 1 < len(ends):
            bl = bl[:ends[k - 1]]
        pl["beats"] = bl
        pl["note"] = "the rest of the plan (and the solution) is told only in the later chapters"
        return json.dumps(pl, ensure_ascii=False)
    chapters, summary, last, total, k, force_final, final_tries = [], "", "", 0, 0, False, 0
    carry = []                                        # beats of a chapter that failed go to the next one
    while k < max_ch:
        k += 1
        # without a plan: chapter 2 ends the story - unless the story so far is clearly too short for the
        # 20-minute minimum (11 Nov 2026: chapters of 500-650 words gave 11-15 minute videos); then one more
        # chapter comes before the ending
        final = force_final or k == max_ch or (not share and k >= 2 and total >= words_per * 0.6 * (k - 1))
        mine = (carry + share[k - 1]) if share and k - 1 < len(share) else []
        if share and final and k - 1 < len(share):
            mine = carry + [b for s in share[k - 1:] for b in s]
        rule = (f"\nLONG STORY - CHAPTER {k} (of {n_ch if share else f'about {n_ch}'}): today's video is ONE long "
                f"story of about {int(LONG_MIN)} minutes, written chapter by chapter. Write ONLY chapter {k}. ")
        if mine:
            first_no = (starts[k - 1] + 1 - len(carry)) if k - 1 < len(starts) else 1
            rule += ("THIS CHAPTER TELLS EXACTLY THESE BEATS OF THE MASTER OUTLINE, IN THIS ORDER - nothing from the "
                     "beats before them (already told), nothing from the beats after them (later chapters): "
                     + " | ".join(f"beat {first_no + i}: {b}" for i, b in enumerate(mine)) + ". Every beat becomes "
                     "one or more full scenes, lived in dialogue. ")
        else:
            rule += "Tell the NEXT beats of the MASTER OUTLINE in order (continue from where the story so far stopped). "
        if k == 1 and opening == "recap":
            rule += ("It opens THIS PART of the series: first the narrator's short recap of where the last part ended "
                     "(3-4 lines), then the story goes on from that exact moment - no new beginning. ")
        elif k == 1:
            rule += ("It is the real BEGINNING: the hook line, then when / who / where from / why / how they came, "
                     "the people, ordinary life and the first strange signs. ")
        else:
            rule += (f"Continue EXACTLY from where chapter {k - 1} stopped - same people, names, place and time; no "
                     f"recap, no new introduction, no hook line. Story so far:{summary}\nThe last lines were (ALREADY "
                     f"SPOKEN - never repeat or re-tell them, start with what happens NEXT): {last}\n")
        rule += (("This is the LAST chapter of THIS PART of a series: tell this part's remaining beats and STOP at its "
                  "big turning point on a strong cliffhanger - the mystery is NOT solved yet, the next part continues "
                  "it. " if ending == "cliffhanger" else
                  "This is the FINAL chapter: tell all remaining beats - the climax, the twist, a full resolution scene "
                  "that explains everything and what became of every person, then the last chilling line. ") if final else
                 "End the chapter on a strong cliffhanger that leads straight into the next chapter (never say "
                 "'next part' or 'to be continued'). Do NOT end the story yet. ")
        rule += ("TIME ONLY MOVES FORWARD: this chapter starts at the moment the last one ended and goes on in order - "
                 "never jump ahead ('a month later', 'next year') and never go back to an earlier night; the past "
                 "comes in ONLY as a character's spoken memory. "
                 "LANGUAGE: every spoken line ONLY in " + LANGS[lang]["name"] + " (pure Kolkata cholit for Bengali) - "
                 "never an English sentence in the text (English only in the 'en' field). "
                 "EVERY SCENE ENDS COMPLETE: its last line is a finished sentence and its moment is over (an action done, "
                 "a question asked, a shock seen) - never stop a scene in the middle of a thought, a sentence or an "
                 "action; the NEXT scene picks up from exactly that point. "
                 "NEVER SAY A THING TWICE: no sentence, fact or event is repeated; the storyteller never repeats what a "
                 "character has just said (no 'she said she would not go' next to 'I will not go'). "
                 "NO JUMPS: every scene starts where the previous one ended, or with a clear spoken bridge (time and "
                 "place: 'সেই রাতেই...', 'পরদিন সকালে, থানায়...'); no person, place or event appears from nowhere. "
                 + ("Use ONLY the people, places, clues and promises already in the story so far - no new characters "
                    "or new threads now; tie every open thread. " if final else "") +
                 "Also add the key \"chapter_summary\": ENGLISH, 5-7 sentences - exactly what happened in this "
                 "chapter, with names, decisions, clues and open questions.\n")
        length = (f"- LENGTH OF THIS CHAPTER: {sc_lo} to {sc_hi} scenes, about {words_per} spoken words (never much more). Slow-burning, real "
                  "conversations, every moment lived - never rushed. The length comes from living the planned beats "
                  "fully (talk, doubt, small real details) - NEVER from extra events, repeated scenes or changing "
                  "the planned order.")
        try:                                         # a shorter chapter is kept (no costly rewrite) -
            er = extra_rules
            if full_outline and full_outline in er:
                er = er.replace(full_outline, outline_for(k, final))
            if not final:
                er = er.replace("This is the FINAL part: solve the mystery completely.", "")
                rule += ("NOT THE END YET: in this chapter do NOT solve the mystery, do NOT reveal the twist and do "
                         "NOT wrap up the story - that happens only in the last chapter. ")
            s = make_story(lang, theme, history, fmt=fmt, part=0, prev=None, extra_rules=er + rule,
                           length=length, min_w=int(words_per * 0.88))   # ... more chapters make up the length
        except ClassicUnknown:
            raise
        except Exception as e:
            if k == 1:
                raise
            if final:
                final_tries += 1
                if final_tries >= 2:
                    log(f"  the last chapter failed twice ({str(e)[:100]}) - a closing passage will be written")
                    STATE["ending_cut"] = True
                    STATE["short_plan"] = True
                    break
                k -= 1                               # try the ending again
                continue
            if share:                                # same beats once more, then they go with the next chapter
                if STATE.get("ch_retry") != k:
                    STATE["ch_retry"] = k
                    log(f"  chapter {k} failed ({str(e)[:100]}) - trying it once more")
                    k -= 1
                else:
                    log(f"  chapter {k} failed again - its beats go into chapter {k + 1}")
                    carry = mine
                continue
            log(f"  chapter {k} failed ({str(e)[:100]}) - the next chapter will end the story")
            force_final = True
            k -= 1
            continue
        carry = []
        s = edit_story(s, lang, classic=classic, brief=STATE.get("brief", ""), outline=outline_for(k, final),
                       chapter=(k, n_ch, final))
        chapters.append(s)
        summary += f"\nChapter {k}: {s.get('chapter_summary') or s.get('episode_summary') or ''}"
        tail = [f"{ln.get('speaker', '')}: {ln.get('text', '')}" for ln in (s["scenes"][-1].get("lines") or [])][-8:]
        last = (f"[place: {s['scenes'][-1].get('place', '')}] " + " / ".join(tail))    # v89: more of the seam
        words = sum(len(str(ln.get("text", "")).split()) for sc in s["scenes"] for ln in sc.get("lines") or [])
        total += words
        log(f"Chapter {k} written: {len(s['scenes'])} scenes, {words} words (story so far {total} words, "
            f"~{total / wpm:.0f} min)" + (" - the ending" if final else ""))
        if final:
            break
        # (13 Nov 2026: Google's strong models were used up, the weaker ones wrote 550-650 words a chapter -> a 16-minute
        # video) a chapter far too short: the rest of the plan is shared over ONE MORE chapter, so the story still
        # reaches its length by living the planned beats (never by adding new events)
        if (share and k < len(share) and max_ch < n_ch + 2 and total < words_per * 0.72 * k
                and len(share[k]) >= 2 and env("EXTRA_CHAPTER") != "0"):
            h_ = len(share[k]) // 2
            share = share[:k] + [share[k][:h_], share[k][h_:]] + share[k + 1:]
            ends, starts, c_ = [], [], 0
            for s_ in share:
                starts.append(c_)
                c_ += len(s_)
                ends.append(c_)
            max_ch += 1
            n_ch = max_ch
            log(f"  chapter {k} came out short ({words} words) - the rest of the plan now goes over "
                f"{max_ch - k} chapters, so the story still gets its length")
    if not chapters:
        raise RuntimeError("no chapter written")
    story = dict(chapters[0])
    story["scenes"], off, reveal, chars = [], 0, {}, {}
    for s in chapters:
        for c in s.get("characters") or []:
            if isinstance(c, dict) and c.get("name"):
                chars.setdefault(str(c["name"]).split()[0].lower(), c)
        for g, n in (s.get("ghost_reveal") or {}).items():
            try:
                reveal.setdefault(g, int(str(n)[:2].strip() or 0) + off)
            except ValueError:
                pass
        story["scenes"] += s.get("scenes") or []
        off += len(s.get("scenes") or [])
    story["characters"] = list(chars.values())
    story["ghost_reveal"] = reveal
    end = chapters[-1]
    for k in ("ending_line", "next_story", "comment_question", "guess", "mystery_answer", "episode_summary"):
        if end.get(k):
            story[k] = end[k]
    if chapters[0].get("cold_open"):                 # v102: the new opening line is written with the first chapter
        story["cold_open"] = chapters[0]["cold_open"]
    story["summary"] = summary.strip()
    try:
        fix_language(story, lang)
    except Exception as e:
        log("  language check skipped:", str(e)[:120])
    try:
        continuity_bridges(story, lang)
    except Exception as e:
        log("  continuity check skipped:", str(e)[:120])
    if ending == "resolve":                           # v102: the closing first, so the line check reads it too
        try:
            ensure_ending(story, lang, cut_short=bool(STATE.pop("ending_cut", False)))
        except Exception as e:
            log("  ending check skipped:", str(e)[:120])
    try:
        line_flow_check(story, lang)
    except Exception as e:
        log("  line-by-line check skipped:", str(e)[:120])
    words = sum(len(str(ln.get("text", "")).split()) for sc in story["scenes"] for ln in sc.get("lines") or [])
    log(f"LONG STORY: {len(chapters)} chapters, {len(story['scenes'])} scenes, {words} words "
        f"(~{words / wpm:.0f} minutes of video)")
    return story


SHORT_LENGTH = ("- LENGTH: a COMPLETE short radio thriller of 5-8 minutes: 10 to 14 scenes, 650-950 spoken words. "
                "3-4 characters, one place, one tight frightening event, a twist and a clear explanation at the end - "
                "short but complete, never rushed.")


class ClassicUnknown(Exception):
    pass


class _Saved(Exception):
    pass


SCRIPTS = {}                 # the next parts of today's series, written today, posted on the next days


def prewrite_parts(story1, lang, theme, history, fmt, total, extra_rules, special):
    """A long story: write ALL its parts now, in one go, so they fit together exactly; parts 2-3 are saved and
    posted on the next days unchanged."""
    out, prev = {}, {"title": story1.get("title"), "summary": story1.get("summary", ""),
                     "part2_plan": story1.get("part2_plan", ""), "characters": story1.get("characters"),
                     "setting": story1.get("setting", "")}
    for p in range(2, total + 1):
        try:
            log(f"Writing part {p} of {total} now (it will be posted on day {p}) ...")
            s = make_story(lang, theme, history, fmt=fmt, part=p, prev=dict(prev), extra_rules=extra_rules,
                           total=total)
            s = edit_story(s, lang, brief=STATE.get("brief", ""), outline=STATE.get("outline", ""))
            s.pop("choice", None)
            s["characters"], s["setting"] = prev["characters"], prev["setting"]
            out[str(p)] = s
            prev["summary"] = s.get("summary") or (prev["summary"] + " " + str(s.get("episode_summary", "")))
            prev["part2_plan"] = s.get("part2_plan", "")
        except Exception as e:
            log(f"  part {p} could not be written now ({str(e)[:120]}) - it will be written on its day")
            break
    return out


def pick_classic_any(history, lang):
    """the next famous-writer story not told yet in this language"""
    used = {h.get("classic_id") for h in history if h.get("lang") == lang}
    left = [c for c in CLASSICS if c[0] not in used] or CLASSICS
    return left[0]


def pick_classic(history, lang):
    """the day's first horror video (1 PM) on every day without Karna Pishachini - a famous writer's story"""
    days = [int(x) for x in re.findall(r"\d", env("CLASSIC_DAYS") or "6")]
    now = dt.datetime.now(extras.IST)
    if now.weekday() not in days or env("CLASSICS") == "0":
        return None
    today = now.date().isoformat()
    for h in history[-6:]:
        try:
            if h.get("special") == "classic" and \
                    dt.datetime.fromisoformat(h["date"]).astimezone(extras.IST).date().isoformat() == today:
                return None
        except Exception:
            pass
    used = {h.get("classic_id") for h in history if h.get("lang") == lang}
    left = [c for c in CLASSICS if c[0] not in used] or CLASSICS
    return left[0]


def bn_of(name):
    """Bengali 'of': ঠাকুর -> ঠাকুরের, পো -> পো-র, সাকি -> সাকির"""
    last = name.strip()[-1:]
    if last in "ািীুূেৈোৌ":
        return name + "র"
    if "\u0995" <= last <= "\u09b9" or last in "ড়ঢ়য়":
        return name + "ের"
    return name + "-এর"


def classic_rule(c, lang):
    k = 0 if lang == "bn" else 1
    writer, book, title = c[1][k], c[2][k], c[3][k]
    world = len(c) > 5 and c[5]
    if lang == "bn" and world:
        intro = f"'আজকের গল্প বিশ্ববিখ্যাত লেখক {bn_of(writer)} বিখ্যাত গল্প অবলম্বনে - \"{title}\"।'"
    elif lang == "bn":
        intro = (f"'আজকের গল্প {bn_of(writer)} লেখা " + (f"\"{book}\" বইয়ের " if book else "") + f"গল্প \"{title}\"।'")
    elif world:
        intro = f"'आज की कहानी विश्व-प्रसिद्ध लेखक {writer} की मशहूर कहानी पर आधारित है - \"{title}\"।'"
    else:
        intro = (f"'आज की कहानी {writer} की लिखी " + (f"\"{book}\" से " if book else "") + f"कहानी \"{title}\" है।'")
    return CLASSIC_RULE.format(en=c[4], lang=LANGS[lang]["name"], intro=intro)


CHAPTER_CRAFT = """
CHAPTER CRAFT (you write ONE CHAPTER of a longer story - NOT a whole story):
- Tell ONLY this chapter's beats, in order, fully lived in scenes and dialogue; the story goes on after it.
- Do NOT open with a hook line, a flash-forward or a scene from later; do NOT introduce again the people the
  listeners already know; do NOT sum up or end the story - unless the rules below say this is the first / last
  chapter.
- SHOW, don't tell; every scene has concrete detail of sight, sound, smell, touch; each person keeps their own
  way of talking; real, natural dialogue.
- Scenes flow into each other like a film, time only moves forward, details stay consistent.
"""


def chapter_prompt(prompt, extra_rules):
    """The main story prompt is written for a WHOLE story (a hook first, a full plot, a satisfying ending). For a
    chapter of a long story that made each chapter a little story of its own - it 'ended', and the next chapter
    began again with a hook and an introduction. So for chapters those parts are replaced."""
    mt = re.search(r"LONG STORY - CHAPTER (\d+)", extra_rules or "")
    if not mt:
        return prompt
    k = int(mt.group(1))
    last = "This is the FINAL chapter" in extra_rules or "LAST chapter of THIS PART" in extra_rules
    p = prompt.replace("Write ONE brand-new horror story in", "Write ONE CHAPTER (one part, NOT a whole story) of a "
                       "long brand-new horror story in")
    p = p.replace(extras.STORY_CRAFT, CHAPTER_CRAFT)
    p = p.replace("- Before writing, plan the whole plot (beginning - rising dread - trap - face-to-face - twist), then "
                  "write it\n  scene by scene without shortcuts.", "- Follow the master outline's beats for THIS chapter only.")
    if k > 1:
        p = p.replace(HORROR_HOOK, "")
        p = p.replace("  * the FIRST line is a chilling hook (a strange fact, a warning, or a scream) - no slow introduction;",
                      "  * the FIRST line continues EXACTLY from the previous chapter's last moment - no hook, no new start;")
        p = p.replace("(for scene 1: 'cold open')", "(for scene 1: how it continues from the previous chapter's last moment)")
    if not last:
        p = p.replace("a satisfying ending", "a strong cliffhanger at the end of the chapter")
    return p



STORY_STRENGTH = """
STORY STRENGTH (the owner's rule, 23 Nov 2026 - read it before writing a single line):
1. ONE gripping question from the first minute (what is it? who is it? will they get out?) - answered only at the end.
2. EVERY scene changes something: a new clue, the danger comes closer, a secret comes out, someone decides
   something. No scene that only repeats a feeling or a description.
3. The fear climbs in steps: a small strange sign -> proof it is real -> the first direct meeting -> the worst
   moment -> the answer / twist. Each step bigger than the last.
4. The people ACT: they decide, search, follow, hide, run, fight back, save someone - they do not only talk about
   being afraid.
5. The ending pays off what was planted earlier: a surprise that is fair, never a cheat; one strong last image.
6. NEVER say anything twice: no sentence, idea, description or 'as I said' that the listener has already heard,
   no recap, no line repeated by another character. Every line is NEW information or a NEW feeling.
7. Concrete senses (a sound, a smell, an object, the name of a place) instead of general words like 'scary'.
8. Say plainly what the body does IN THE NARRATION, in the story's own language (walks in, sits down, runs, looks
   back, points at the door, falls, hides). The spoken words are ONLY what is said aloud: NEVER put an English
   word, a stage direction or a note in quotes / brackets inside "text" - the voice would read it out. (A line's
   own JSON key "action", where the format has one, may say in English what the speaker does.)
9. The plot holds together from the first line to the last: every event follows from the one before, the same
   person keeps the same name, the same place stays the same place, nothing that happened is forgotten or
   contradicted, and the ending answers the question of the beginning.
"""

def make_story(lang, theme, history, fmt=None, part=0, prev=None, extra_rules="", total=2, length=None, min_w=None,
               prompt_only=False):
    """part=0: one complete story; part=1: first half of a 2-part series (ends on a cliffhanger);
    part=2: the final part, continuing `prev` (saved from part 1)."""
    if MOCK and not prompt_only:
        return mock_story(lang)
    key = env("GEMINI_API_KEY") if prompt_only else need_env("GEMINI_API_KEY")
    L = LANGS[lang]
    old_titles = [h["title"] for h in history[-60:] if h.get("lang") == lang]
    fmt = fmt or random.choice(FORMATS)
    cliff_keys = ("Also add JSON keys: \"summary\" (ENGLISH, 5-8 sentences: EVERYTHING that has happened so far in "
                  "the whole series, including earlier parts) and \"part2_plan\" (ENGLISH, 4-6 sentences: how the NEXT "
                  "part continues). And a key \"choice\": the big decision the main character faces at the cliffhanger, "
                  "which the VIEWERS will vote on: {\"question\": short question in the story language, \"option1\": "
                  "2-5 word choice in the story language, \"option2\": 2-5 word choice in the story language, "
                  "\"plan1\": ENGLISH how the next part goes if option 1 wins, \"plan2\": ENGLISH how it goes if "
                  "option 2 wins}.\n")
    if part == 1:
        series_rule = ("\nSERIES: this is PART 1 of a multi-part horror series (a BIG story that is too long and too "
                       "frightening for one video). Introduce the people and the cursed place, build the fear slowly and "
                       "STOP at the most frightening cliffhanger, unresolved. Decide how many parts the WHOLE story needs: "
                       "add a key \"total_parts\": 2 or 3 (3 only if the plot is truly big, with a new layer of horror "
                       "in each part). " + cliff_keys)
    elif part >= 2 and prev:
        series_rule = (f"\nSERIES: this is PART {part} of {total} of a horror series. Title of part 1: {prev.get('title')}. "
                       f"What happened so far: {prev.get('summary')} Planned continuation: {prev.get('part2_plan')} "
                       f"Use EXACTLY these characters (same names, same looks): "
                       f"{json.dumps(prev.get('characters'), ensure_ascii=False)} and this setting: {prev.get('setting')}. "
                       "Begin with a short gripping recap by the narrator (2-3 lines), then continue - the horror must be "
                       "even WORSE than in the previous part. ")
        if part < total:
            series_rule += ("This is a MIDDLE part: reveal one terrible new secret, and STOP again at an even bigger "
                            "cliffhanger, unresolved. " + cliff_keys)
        else:
            series_rule += "This is the FINAL part: end with a shocking twist that answers the whole mystery.\n"
        vote = prev.get("vote")
        if vote:
            series_rule += (f"VIEWERS VOTED: {vote['v1']} chose '{vote['option1']}', {vote['v2']} chose "
                            f"'{vote['option2']}'. This part MUST follow the winning choice: {vote['plan']} "
                            "The narrator's FIRST line thanks the viewers and says most of them chose "
                            f"'{vote['winner_text']}' - and that is exactly what happened next...\n")
    else:
        series_rule = ""
    prompt = f"""
You are India's best {L['name']} horror storyteller, writing for a horror story video page.
Write ONE brand-new horror story in {L['name']} ({L['script']} script; simple, natural,
spoken {L['name']} that ordinary people use). Idea to build on: {theme}.
You may use classic Indian folk ghosts (chudail, brahmadaitya, shankchunni - spelt শাঁকচুন্নি, nishi, pishach, vetal, daayan...)
but the plot must be your OWN or built on the SOURCE STORY given below (a legend / folk tale / haunted-place
story / public-domain story). Never copy a copyrighted modern book, film or series; no real people's names.
Must be different from these earlier stories: {json.dumps(old_titles, ensure_ascii=False)}

Story rules:
{length or """- LENGTH: a LONG, slow-burning story: 18 to 24 scenes, 8-10 minutes when spoken - at least 1200 spoken words.
  Take time for real life, real conversations and the slow build of dread. Never rush the
  ending; the story must feel complete."""}
- It must be GENUINELY SCARY and impossible to stop listening:
  * the FIRST line is a chilling hook (a strange fact, a warning, or a scream) - no slow introduction;
  * every scene ends with a small cliffhanger, the fear grows scene by scene;
  * use the five senses - but with FRESH details that belong only to THIS place and THIS story (what this very
    room, river, hostel or village really smells, sounds and feels like), never stock phrases;
  * the ghost is shown little by little (a shadow, then a voice, then a face) - the full reveal comes late;
  * 2-3 real jump scares, and a shocking twist ending that makes people comment.
  Keep the narration moving at a natural pace - short punchy sentences in tense moments.
- TERRIFYING but NOT gory: no blood, no violence details, no harm to children, nothing sexual. The fear can be
  very strong: the ghost's horrifying look described slowly (hollow black eyes, a neck turned the wrong way, feet
  turned backward, long wet hair over the face, nails scraping wood), a ghost that is cunning and getting closer
  every scene, someone who vanishes in the night, a death that is only hinted at (found the next morning, eyes
  open, cold as ice), a real threat to the hero until the very last line.
- EXACT, CORRECT WORDS: every word must be a real, correctly spelled word with exactly the right meaning; no
  made-up words, no word-for-word translation from English, no wrong word just because it sounds similar. Use
  strong, vivid, precise words instead of flat words like 'ভয় লাগল' - show the fear through what the person
  DOES and NOTICES (his hand stops on the latch, he counts the steps, he cannot swallow). NO STOCK PHRASES: never
  use these worn-out lines: {', '.join(CLICHES[lang][:14])} - invent a new, exact image for every moment, and never
  use the same image twice in one story. Before
  answering, re-read every line once and correct any wrong or unnatural word.
- 2 to 5 characters plus a narrator. Real dialogue between characters (short, natural lines). Every "speaker"
  is EXACTLY a name from "characters" (in English letters) or "narrator" - every person who speaks must be in
  "characters" with the right gender, so a woman always gets a woman's voice.
- A CLASSIC BENGALI RADIO THRILLER (the quality of the best Sunday-night audio dramas of Kolkata): the story is
  PERFORMED, not read - most of it is living dialogue between the characters (at least 60% of the words), each
  with their own way of speaking (an old aunt, a college boy, a cunning priest...), real arguments, jokes,
  silences and fear in their own words; the narrator only bridges time and place and sets the mood in a few
  calm, grave lines. Rich sound in every scene. A literary, adult, slow-burning story - intelligent and deeply
  unsettling, never childish or cheap.
- THE LISTENER ALWAYS KNOWS WHO IS SPEAKING (it is heard, not seen): each character has his/her own way of
  speaking; when a new person starts to speak, make it clear naturally - they are called by name ('রতনদা, তুমি
  শুনলে?'), or the narrator names them in a short bridge ('সরলা পিসি ফিসফিস করে বললেন...'). Never a line
  where the listener must guess who said it.
- REALISTIC DECISIONS (very important): every person acts like a real person would. When someone decides
  something (to leave, to call the police, to open the door, to tell nobody), the story must FOLLOW IT UP in its
  own scene: either he does it and we see what happens, or we SEE why he could not (the last bus has gone, his
  mother falls ill, the door will not open, he is tricked) - never a decision that is silently forgotten. Every
  surprising event is prepared earlier (no coincidences that solve or create problems).
- INTRODUCE EVERY CHARACTER: the first time anyone appears, the listener hears their NAME and WHO they are
  (relation, job, age) - naturally, in narration or dialogue ('আমার মামা, নীলকণ্ঠ আচার্য...', 'পাশের বাড়ির
  বউ, সরলা...'). Use the names often so the listener always knows who is speaking and who is in the room.
- ONE UNBROKEN STORY LINE (like a well-made film): plan the whole story first as a chain of cause and effect,
  then write it. Every scene happens BECAUSE of the scene before it and leads to the next; every new person,
  place or event is explained; nothing is forgotten (a clue, a promise, a person who left must come back).
  Tell everything in time order.
- A CLEAR BEGINNING, A FULL MIDDLE AND A CLEAR END (never an abrupt start or an abrupt end):
  * BEGINNING (scenes 1-4): the hook line, then WHO the main person is (name, home, family, situation), WHY and
    HOW he/she came to this place, WHERE and WHEN we are, the other people (each introduced), ordinary life -
    and the first small strange sign.
  * MIDDLE (about scenes 5-12): at least THREE separate events, each stronger than the last (a sign, then a
    sighting, then a real attack/loss); the people react, talk, argue, investigate; a clue is found; a false
    lead; a midpoint discovery that changes everything. Never skip from the first sign straight to the end.
  * END (the last 3-4 scenes): the climax (the confrontation / the trap), the twist, then a RESOLUTION scene
    that clearly explains what really happened and why (the listener must understand the whole mystery), what
    became of every main character, and only then the last chilling line. Never end on a sudden cut.
- TRUE TO THE BELIEF: any ghost, spirit, yogini, ritual or custom must be exactly as the tradition and the
  research brief describe it (its form, how it comes, what it can do, its rules). A spirit that in the tradition
  comes only when called or bound must never just appear without that reason.
- Each scene has 4 to 7 lines. The narrator describes; characters speak only their own words
  (no "he said" inside dialogue). Narrator lines 25-50 words, dialogue lines 4-20 words.
- Telling style for this story: {fmt}
{series_rule}{extra_rules}{STORY_STRENGTH}
- Every picture must show exactly what that scene's lines describe.
- THE STORY IS TOLD IN ORDER like a real storyteller (never a flash-forward). It OPENS exactly the way the FRESH
  BRIEF below says (its opening device) - never the same kind of opening as our earlier stories, never a stock
  first sentence. Early on, naturally and in this story's own way, the listener learns when it happened, who the
  main person is, where they come from and why they are in this place - the listener must always know where we
  are, who is there, how and why.
- PLANT A CLUE: early, show one small, innocent-looking thing that belongs ONLY to this story (the FRESH BRIEF names
  it) - at the end it turns out to be the key to the whole horror.
- A SOUND THAT STARTS IN THE MIDDLE OF A SCENE (the rain begins, a bell rings, a storm rises, a dog starts to
  howl) is NEVER "ambience" - it is an "sfx" on the exact word that names it, so it is heard exactly when it is
  said, not before and not after. "ambience" is only what is heard from the first to the last line of the scene.
- BACKGROUND SOUND MUST BE EXACT: each scene's "ambience" is ONLY what can really be heard in that exact place at
  that time (indoors at night with rain outside = 'heavy rain heard from inside a closed room'; a village pond at
  dusk = 'frogs and crickets at a village pond'). Never a sound that is not there. Each sfx only for a real event
  in the words.
- SCENES FLOW INTO EACH OTHER like a film: the end of every scene leads straight into the start of the next (the
  same moment continuing, a sound or a question that the next scene picks up, or a clear time/place bridge such
  as 'that night...', 'the next morning at the station...'). Never jump to an unrelated moment; the listener must
  always know where we are, who is there and why. Keep every detail consistent (names, time, place, who knows what).
- SOUND DESIGN like a radio horror drama: for every line think what the listener should HEAR.
  When a line mentions a door, footsteps, knocking, wind, rain, a scream, bells, a phone, breaking glass,
  put that exact sound in that line's "sfx" with the right timing. 0-3 sfx per line, only real story events.
  SOUND MUST BE IN SYNC: if the words of the line name the sound ("দরজায় টোকা", "নূপুরের শব্দ", "চিৎকার"), give
  that exact word in "word" so the sound plays at that very moment - never a sound before or after the words
  that describe it. A sound the character REACTS to ("কে ওখানে?") comes "before" the line.
  Be very specific so a real recording can be found ('rusty iron gate creaks open', 'barefoot steps on wet floor',
  'anklet bells (ghungroo) jingling slowly', 'woman laughing in the distance', 'heavy breathing close to ear').
  Every time the ghost comes near, add a ghost sound (cold wind gust, whisper, ghungroo, low growl, slow breathing).
- Think like a film director: every line gets its own camera "shot" showing exactly what that line says
  (close-up of a frightened face, a hand on the door handle, the lamp flickering, a shadow in the corridor...).
- PICTURES MUST BE AUTHENTIC AND LOGICAL, frame by frame, like a real horror film storyboard. For every line
  imagine the exact frame: who is in it (count them), where each one is, the BODY POSITION of each (lying /
  sitting / standing / crouching / hiding / running / frozen), what their HANDS are doing (holding the lantern,
  covering the mouth, gripping the door), where they LOOK, and the FEELING on each face (terror, shock, dread).
  Follow real life and the words exactly: someone hiding under the bed = lying flat under the bed, eyes wide;
  a ghost behind someone = the ghost stands behind them in the dark, the person has not seen it yet. Never add
  people who are not in the line, never show the same character twice, ages and sizes stay true, the ghost
  looks the same every time. Night/day, weather and the place must match the story.
- Give every line an emotion so the voice acts it (whisper when hiding, scared when afraid, shout when screaming).
- Mark "jump_scare": true on 1-3 lines in the whole story where the big scare lands (a sudden sound/reveal).
- THE GHOST'S LAUGH: the ghost must LAUGH - a harsh, piercing, blood-curdling laugh - at 2-4 key moments (when it
  first shows itself, when the hero is trapped, at the final twist). On those lines put the ghost's name in
  "ghost_laugh" (the line can be the ghost's own words or the narrator describing the laugh, e.g. 'অন্ধকার চিরে
  ভেসে এল এক কর্কশ, তীব্র হাসি...'). The ghost's own lines may also contain হা-হা-হা / হি-হি-হি.
{extras.STORY_CRAFT}{HORROR_HOOK}{extras.HORROR_DREAD}{extras.WRITING_RULES.get(lang, "")}{extras.VOICE_ACTING}

Return ONLY JSON with exactly these keys:
{{
 "title": "chilling {L['name']} title, max 60 characters, 1 emoji - it must be TRUE to the video: never 'true story / সত্য ঘটনা' and never a length ('৮ ঘণ্টা', 'সারা রাত')",
 "tagline": "{L['name']} tag line for the thumbnail and Reel, max 8 words: a chilling promise or question under the title (e.g. 'সেই রাতে দরজা খুলেছিল কে?')",
 "title_b": "a SECOND, different {L['name']} title for the same story (another hook, e.g. a question), max 60 characters, 1 emoji - used if the first title gets few clicks",
 "thumbnail_text": "2-4 BIG {L['name']} words that create an unbearable curiosity gap or warning (e.g. 'রাত ১২টায় দরজা খুলো না!', 'ও এখনো ফেরেনি...', 'কে ডাকছে?') - never just the title",
 "description": "3-4 line suspenseful {L['name']} description that makes people want to watch, ending with a question",
 "hashtags": ["10-14 popular hashtags mixing {L['name']} and English, e.g. #HorrorStory #BhootKiKahani"],
 "setting": "ENGLISH: the ONE main place of the story (architecture, objects, era, weather, time of night, colors). Reused in every picture",
 "characters": [{{"name": "name in English letters", "gender": "male or female",
                  "age": "child, young, adult or old", "kind": "human or ghost",
                  "speech_style": "one of kolkata_cholit, rural_bengali, elderly_formal, child_innocent, non_bengali_hindi_mixed (if the character is non-Bengali, write their Bengali dialogue mixed naturally with Hindi in Bengali script, e.g. 'আরে বাবুজি, হামি তো আগেই বলেছিলাম ওদিকে যাবেন না!')",
                  "look": "ENGLISH, very specific never-changing look: age, face, hair, skin, clothes with exact colors, one special detail. 20-35 words",
                  "name_local": "the name exactly as spoken in the {L['name']} story",
                  "intro": "{L['name']}: ONE short narrator sentence that introduces this person when they first enter the story - name, who they are (relation / job / age) and one telling detail, e.g. 'পাশের বাড়ির সরলা পিসি - বিধবা, একা থাকেন, পাড়ার সব খবর তাঁর কাছে।' For a ghost: only how people first meet it (e.g. 'a woman in a white saree at the ghat'), never revealing early that it is a ghost",
                  "intro_en": "the same intro in English"}}],
 "episode_name": "2-3 word {L['name']} episode name for the thumbnail, eerie and exact (e.g. 'নিশির ডাক', 'পোড়ো বাড়ির ছায়া')",
 "thumbnail_image": {{"hero": "the main human character's name (big in the foreground)", "hero_action": "ENGLISH: pose, what the hands hold (lantern, torch) and the tense face at the scariest moment, e.g. 'holding a brass lantern, looking up toward the window with tense, focused fear'", "second": "the ghost's name", "ghost": "ENGLISH: exactly how THIS story's ghost looks at its scariest (face, eyes, hair, clothes, skin, special detail like backward feet or red saree) - 25-40 words", "second_action": "ENGLISH: where the ghost is and what it does, e.g. 'standing in the upstairs window behind him, staring down'", "place": "ENGLISH: the exact haunted place with rich authentic Bengal details", "moment": "ENGLISH: one sentence - the visual story of the thumbnail"}},
 "plot_outline": ["ENGLISH: one sentence per scene, in order - the whole cause-and-effect chain, written BEFORE the scenes and followed exactly"],
 "scenes": [{{
    "follows_from": "ENGLISH: one sentence - how this scene follows from the previous scene (for scene 1: 'cold open')",
    "characters": ["names VISIBLE in the picture"],
    "action": "ENGLISH: exactly what happens in this scene: who does what, poses, expressions, key objects",
    "place": "ENGLISH: where in the setting + lighting",
    "mood": "one of {MOODS}",
    "ambience": ["1-2 ENGLISH continuous background sounds that fit THIS place and moment, e.g. 'heavy rain on tin roof', 'night crickets in fields', 'wind howling through broken windows', 'old wall clock ticking', 'river flowing at night', 'distant temple bells'"],
    "lines": [{{"speaker": "narrator or a character name", "text": "{L['name']} text",
                "en": "the same line translated to natural English (for subtitles)",
                "emotion": "one of {EMOTIONS}",
                "delivery": "ENGLISH acting direction for the voice (pitch, speed, loudness, feeling)",
                "voice_text": "same words as text, with 0-2 sound tags like <gasp> or <sigh> where they fit",
                "action": "ENGLISH 2-8 words, ONLY here (never inside text): what the SPEAKER's body does while saying this line (walks in / sits down / points at the door / runs away / looks back / claps / bows) or ''",
                "sfx": [{{"sound": "ENGLISH short sound name of what HAPPENS in this line, e.g. 'old wooden door creaks open', 'slow footsteps on wooden floor', 'glass shatters', 'three knocks on door', 'woman screams far away', 'dog howls', 'match strike', 'thunder crack', 'bangles jingling', 'heavy breathing'",
                          "word": "the EXACT word of this line's text (copied letter by letter) at which the sound is heard, e.g. for 'হঠাৎ দরজায় তিনবার টোকা পড়ল' the word is 'টোকা' - the sound plays exactly on that word; '' if the sound is not mentioned in the words",
                          "when": "only when word is '': before (sound first, then the line), during, or after (line first, then the sound)"}}],
                "jump_scare": false,
                "ghost_laugh": "",
                "image": {{"prompt": "ENGLISH picture prompt for THIS line, 30-50 words, like a horror film still: WHO/WHAT is in frame and their exact action, pose and facial expression matching the words of this line, WHERE (which part of the setting), camera (extreme close-up / close-up / wide / over-the-shoulder / low angle), light source (lantern, moonlight, lightning), key objects. Only things that can be SEEN. Every line gets a different picture that matches its words exactly",
                           "people": [{{"name": "a character name exactly as in characters", "pose": "lying / sitting / standing / crouching / hiding / running / frozen / floating ...", "doing": "exactly what the body and HANDS do, e.g. 'gripping the lantern with both hands'", "where": "left / middle / right of the frame, and on or near what (in the doorway, under the bed, behind the tree)", "feeling": "facial expression and emotion, e.g. 'wide eyes, frozen in terror'"}}],
                           "characters": ["names VISIBLE in this picture, in order from LEFT to RIGHT; [] if only a place or object is shown"]}}}}]
 }}],
 "ending_line": "one short {L['name']} line from the narrator that leaves a chill - NOT a line already in the last scene",
 "cold_open": {{"speaker": "who says it (usually the ghost, or a terrified character)", "text": "{L['name']}: ONE NEW line (max 14 words) heard in the very first seconds before the title - a threat, a cry, a chilling question from the scariest moment. It must NOT be any line of the story (different words, never a copy) and never tell the ending"}},
 "comment_question": "one short {L['name']} question to viewers that makes them comment (e.g. 'आप होते तो क्या करते?'), with 1 emoji",
 "mystery_answer": "only for a which-suspect mystery: the right number (1, 2 or 3) as asked in the story; otherwise 0",
 "teaser_scene": "number: the scene (1 = first) where the most gripping 50 seconds START - used for the Reel/Short teaser",
 "ghost_reveal": {{"<each ghost's name>": "number: the scene (1 = first) where the LISTENERS first realise this character is a ghost (before that it speaks like a normal person)"}},
 "guess": {{"question": "{L['name']}: ONE short question for the viewers at the middle of the story about what is really going on / who is behind it / what happens next (max 14 words)", "options": ["3 short {L['name']} answers (2-6 words), only one right"], "answer": "1, 2 or 3: the right option (revealed by the ending)"}},
 "next_story": {{"title": "{L['name']} title of a DIFFERENT, brand-new horror story for tomorrow (max 40 characters)", "hook": "ONE chilling {L['name']} sentence that makes people wait for it (max 18 words)", "idea": "ENGLISH, 2-3 sentences: its premise, place and the central horror (it will be written tomorrow exactly from this)"}}
}}
Every scene object also has "chapter": "2-4 word {L['name']} chapter name for YouTube chapters".
"""
    prompt = chapter_prompt(prompt, extra_rules)      # a chapter of a long story is NOT a whole story
    if prompt_only:
        return prompt
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 1.0, "responseMimeType": "application/json",
                                 "maxOutputTokens": 60000}}
    last_err = None
    best, min_words = None, min_w or int(env("MIN_WORDS") or 950)       # ~950+ spoken words = 8+ minutes
    models = gemini_models(key)
    waits = [0, 90, 180, 300, 300, 420]           # Google's servers are sometimes busy for a while: be patient
    for round_no, wait in enumerate(waits):
        if min_w and best and round_no >= 1 and best[0] >= min_words * 0.6:
            log(f"  keeping the longest version ({best[0]} words) - no more rewriting (saves the Gemini limit)")
            return best[1]
        if wait and round_no <= 2:                # Gemini busy: try the backup writer before waiting
            try:
                text = extras.freemodel_text(body["contents"][0]["parts"][0]["text"])
                if text:
                    story = extras.load_json_loose(text)
                    if story.get("unknown"):
                        raise ClassicUnknown()
                    assert story.get("title") and len(story.get("scenes", [])) >= 6
                    assert all(s.get("lines") for s in story["scenes"])
                    words = sum(len(str(ln.get("text", "")).split()) for sc in story["scenes"] for ln in sc["lines"])
                    log(f"  backup story: {len(story['scenes'])} scenes, {words} spoken words")
                    if words >= min_words * 0.8:
                        return story
                    if not best or words > best[0]:
                        best = (words, story)
            except ClassicUnknown:
                raise
            except Exception as e:
                log("  backup writer failed:", (str(e) or type(e).__name__)[:150])
        if models and all(x in TEXT_DAY_OUT for x in models):
            log("  every Gemini writing model has used today's free limit - no point waiting")
            break
        if wait:
            log(f"All Gemini models busy - waiting {wait} s (round {round_no + 1}/{len(waits)})")
            time.sleep(wait)
        for model in list(models):
            if model in TEXT_DAY_OUT:
                continue                              # its free limit is over for today
            try:
                log(f"Writing story with {model} ...")
                r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent",
                                  headers={"x-goog-api-key": key}, json=body, timeout=300)
                if r.status_code in (404, 400):
                    raise LookupError(r.text[:300])
                if r.status_code in (429, 500, 502, 503, 504):
                    raise RuntimeError(f"busy ({r.status_code})")
                r.raise_for_status()
                cand = r.json()["candidates"][0]
                text = cand["content"]["parts"][0]["text"]
                text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
                story = extras.load_json_loose(text)     # small JSON mistakes are repaired, not thrown away
                if story.get("unknown"):
                    raise ClassicUnknown()
                assert story.get("title") and len(story.get("scenes", [])) >= 6
                assert all(s.get("lines") for s in story["scenes"])
                words = sum(len(str(ln.get("text", "")).split()) for sc in story["scenes"] for ln in sc["lines"])
                log(f"  story: {len(story['scenes'])} scenes, {words} spoken words")
                if not best or words > best[0]:
                    best = (words, story)
                if words < min_words:
                    body["contents"][0]["parts"][0]["text"] = prompt + (
                        f"\n\nIMPORTANT: your last story had only {words} spoken words - far too short. "
                        f"Write at least {min_words + 150} spoken words: more scenes and more lines per scene.")
                    raise ValueError("story too short - asking for a longer one")
                return story
            except ClassicUnknown:
                raise
            except LookupError as e:
                last_err = e
                models.remove(model)
            except Exception as e:
                last_err = e
                log("  trying next model:", (str(e) or type(e).__name__)[:200])
                time.sleep(5)
    if best:
        log(f"  using the longest story written ({best[0]} words)")
        return best[1]
    raise RuntimeError(f"Gemini failed: {last_err}")


# ----------------------------------------------------------------- 2. pictures (Cloudflare)
CF_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
CF_BACKUP = "@cf/black-forest-labs/flux-1-schnell"


def fit(img, w=W, h=H):
    """Whole picture in a w x h frame, nothing cut; empty sides filled with a dark blurred copy."""
    img = img.convert("RGB")
    if abs(img.width / img.height - w / h) < 0.03:
        return img.resize((w, h), Image.LANCZOS)
    s = max(w / img.width, h / img.height)
    bg = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    l, t = (bg.width - w) // 2, (bg.height - h) // 2
    bg = bg.crop((l, t, l + w, t + h)).filter(ImageFilter.GaussianBlur(28))
    bg = Image.blend(bg, Image.new("RGB", (w, h), (0, 0, 0)), 0.45)
    s = min(w / img.width, h / img.height)
    fg = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
    return bg


class Cast:
    def __init__(self, story):
        self.setting = ascii_text(story.get("setting", ""))
        self.chars = {}        # key -> dict(name, look, gender, age, kind)
        for c in story.get("characters", []) or []:
            if isinstance(c, dict) and c.get("name"):
                k = ascii_text(c["name"]).lower()
                self.chars[k] = {"name": ascii_text(c["name"]), "look": ascii_text(c.get("look", "")),
                                 "gender": "female" if is_woman(c) else "male",
                                 "age": str(c.get("age", "adult")).lower(),
                                 "kind": str(c.get("kind", "human")).lower()}
        self.ref = None

    def find(self, name):
        k = ascii_text(name).lower()
        if not k:
            return None
        if k in self.chars:
            return self.chars[k]
        # whole words only: "Ma" must not find "Kumar", "Ram" must not find "Ramola"
        w = lambda a, b: re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", b)
        return next((v for kk, v in self.chars.items() if w(k, kk) or w(kk, k)), None)

    def pick(self, names):
        out = []
        for n in names or []:
            c = self.find(n)
            if c and c not in out:
                out.append(c)
        return out or list(self.chars.values())

    def describe(self, chosen):
        return " ".join(f"{c['name']}: {c['look']}." for c in chosen)

    def scene_prompt(self, action, place, names, use_ref):
        """Picture prompt. The exact moment of the story comes FIRST (the picture model follows the start
        of the prompt most), then who is in it, then the place, then the art style."""
        low = ascii_text(action).lower()
        empty = isinstance(names, list) and not names           # [] = a shot with nobody in it
        names = list(names or []) + [c["name"] for c in self.chars.values() if c["name"].lower() in low]
        chosen = []
        for n in names:
            c = self.find(n)
            if c and c not in chosen:
                chosen.append(c)
        if not chosen and not empty:
            chosen = list(self.chars.values())
        who = (f"Characters in the picture (ONLY these, each exactly as described): {self.describe(chosen)} "
               if chosen else "No people in this picture, only the place and the objects described. ")
        p = (f"{ascii_text(action)}. {who}"
             f"Location: {ascii_text(place)}. {self.setting}. Style: {active_art_style()}.")
        if use_ref and chosen:
            p = ("Use image 0 ONLY for how the characters look (same faces, hair, body, clothes). Do NOT copy their "
                 "poses or positions from image 0. Draw this NEW scene with a full background, each character in the "
                 "exact pose and action written here: " + p)
        return p


CF_QUOTA_OUT = False
PIC_W, PIC_H = 1024, 576        # 16:9; scaled up to 1280x720 for the video


def cf_accounts():
    """Cloudflare accounts: primary (CF_ACCOUNT_ID / CF_API_TOKEN) + backup (CF_ACCOUNT_ID_2 / CF_API_TOKEN_2)."""
    out = []
    for suf in ("", "_2"):
        a, t = env("CF_ACCOUNT_ID" + suf), env("CF_API_TOKEN" + suf)
        if a and t:
            out.append((a, t))
    if not out:
        need_env("CF_ACCOUNT_ID")
    return out


CF_ACTIVE = 0


AGNES_SAID = False


def cf_request(model, prompt, ref_path=None, w=PIC_W, h=PIC_H, seed=None):
    """A picture: Cloudflare first (account 1, then 2); when their free daily limit is used up,
    the free Agnes AI pictures (if AGNES_API_KEY is set)."""
    global AGNES_SAID
    if not CF_QUOTA_OUT:
        try:
            return _cf_request_all(model, prompt, ref_path, w, h, seed)
        except RuntimeError:
            if not CF_QUOTA_OUT:
                raise
    if extras.agnes_ok():
        if not AGNES_SAID:
            log("  Cloudflare limit used up - making the rest of the pictures with Agnes AI")
            extras.note("ছবির ফ্রি সীমা শেষ হওয়ায় কিছু ছবি backup দিয়ে হয়েছে")
            AGNES_SAID = True
        if "exact pose and action written here: " in prompt:          # no reference picture on Agnes
            prompt = prompt.split("exact pose and action written here: ", 1)[1]
        return extras.agnes_image(prompt, crop_16x9=(w > h))
    raise RuntimeError("all Cloudflare accounts used up their daily free allocation (4006)")


def _cf_request_all(model, prompt, ref_path=None, w=PIC_W, h=PIC_H, seed=None):
    """Ask Cloudflare for a picture. When one account's free daily limit is used up,
    move on to the next account automatically."""
    global CF_ACTIVE, CF_QUOTA_OUT
    accounts = cf_accounts()
    while CF_ACTIVE < len(accounts):
        try:
            return _cf_request_one(accounts[CF_ACTIVE], model, prompt, ref_path, w, h, seed)
        except RuntimeError as e:
            if any(k in str(e).lower() for k in ("4006", "daily free allocation", "neurons")):
                CF_ACTIVE += 1
                if CF_ACTIVE < len(accounts):
                    log(f"  Cloudflare account {CF_ACTIVE} free limit used up - switching to account {CF_ACTIVE + 1}")
                    continue
                CF_QUOTA_OUT = True
            raise
    CF_QUOTA_OUT = True
    raise RuntimeError("all Cloudflare accounts used up their daily free allocation (4006)")


def _cf_request_one(account, model, prompt, ref_path, w, h, seed):
    acct, token = account
    url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{model}"
    hdr = {"Authorization": f"Bearer {token}"}
    if model == CF_MODEL:
        fields = {"prompt": (None, prompt[:2000]), "width": (None, str(w)), "height": (None, str(h))}
        if seed is not None:
            fields["seed"] = (None, str(seed))
        if ref_path:
            fields["input_image_0"] = ("ref.jpg", open(ref_path, "rb"), "image/jpeg")
        r = requests.post(url, headers=hdr, files=fields, timeout=150)
    else:
        r = requests.post(url, headers=hdr, json={"prompt": prompt[:2000], "steps": 6}, timeout=150)
    if not r.ok:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
    js = r.json()
    img = (js.get("result") or {}).get("image") or js.get("image")
    if not img:
        raise RuntimeError("no image in reply: " + r.text[:200])
    return base64.b64decode(img)


def save_picture(data, path):
    with open(path + ".raw", "wb") as f:
        f.write(data)
    fit(Image.open(path + ".raw")).save(path, quality=93)


def make_cast_sheet(cast, path, seed):
    if MOCK:
        return mock_image(path, seed)
    humans = [c for c in cast.chars.values()]
    _st = active_art_style()
    _ref_kind = "Character model reference sheet" if cartoon25d_on() else "Cast reference photo"
    prompt = (f"{_st}. {_ref_kind}: all these people standing side by side, full body, "
              f"facing the camera, neutral grey studio background, even soft light. {cast.describe(humans)}")
    plain = [c for c in humans if not str(c.get("kind", "")).startswith("ghost")] or humans
    for attempt in range(3):
        if attempt == 1:          # the safety filter said no: gentler words, a new seed
            prompt = soften(prompt)
        elif attempt == 2:        # still no: only the living people (ghosts are drawn later, scene by scene)
            prompt = soften(f"{_st}. {_ref_kind}: all these people standing side by side, full body, "
                            f"facing the camera, neutral grey studio background, even soft light. {cast.describe(plain)}")
        try:
            data = cf_request(CF_MODEL, prompt, w=1024, h=576, seed=seed + attempt * 101)
            with open(path + ".raw", "wb") as f:
                f.write(data)
            im = Image.open(path + ".raw").convert("RGB")
            im.thumbnail((508, 508))
            im.save(path, quality=92)
            cast.ref = path
            return True
        except Exception as e:
            log(f"  cast sheet attempt {attempt + 1} failed: {str(e)[:200]}")
            if CF_QUOTA_OUT and not extras.agnes_ok():
                return False
            time.sleep(6 * (attempt + 1))
    return False


def key_line(grp):
    """of the lines that share one picture: the one most worth showing (the scare, a described action, else the
    first) - so the picture matches what the listener hears most"""
    for ln in grp:
        if ln.get("jump_scare"):
            return ln
    pics = [ln for ln in grp if isinstance(ln.get("image"), dict) and (ln["image"].get("people") or ln["image"].get("prompt"))]
    nar = [ln for ln in pics if str(ln.get("speaker", "")).lower().startswith("narrat")]
    if nar:
        return max(nar, key=lambda ln: len(str(ln.get("en") or ln.get("text", ""))))
    return pics[0] if pics else grp[0]


def make_image(cast, action, place, names, path, seed):
    global CF_QUOTA_OUT
    if MOCK:
        return mock_image(path, seed)
    if CF_QUOTA_OUT and not extras.agnes_ok():
        return False
    tries = []
    if cast.ref:
        tries.append((CF_MODEL, cast.scene_prompt(action, place, names, True), cast.ref))
    tries.append((CF_MODEL, cast.scene_prompt(action, place, names, False), None))
    tries.append((CF_BACKUP, cast.scene_prompt(action, place, names, False)[:1500], None))
    soft = False
    for attempt, (model, prompt, ref) in enumerate(tries):
        try:
            if soft:
                prompt = soften(prompt)
            save_picture(cf_request(model, prompt, ref, seed=seed + (attempt * 77 if soft else 0)), path)
            return True
        except Exception as e:
            if "flagged" in str(e).lower() or "3030" in str(e):
                soft = True                       # safety filter: next try uses gentler words
            if any(k in str(e).lower() for k in ("allocation", "4006", "quota", "neurons")) and not extras.agnes_ok():
                CF_QUOTA_OUT = True               # free daily limit used up: reuse earlier pictures
                log("  Cloudflare daily free limit reached - reusing earlier pictures with new camera moves")
                return False
            log(f"  picture attempt {attempt + 1} ({model.split('/')[-1]}) failed: {str(e)[:200]}")
            time.sleep(6 * (attempt + 1))
    return False


SOFT_WORDS = {
    "corpse": "still figure", "dead body": "figure lying still", "dead": "lifeless-looking", "blood": "red paint",
    "bloody": "stained", "kill": "chase", "killed": "gone", "murder": "mystery", "knife": "old key",
    "skull": "old stone", "demon": "shadowy figure", "possessed": "strange-eyed", "hanging": "standing",
    "terrified": "worried", "screaming": "calling out", "horror movie": "mystery movie", "ghost": "pale figure",
    "witch": "old woman", "grave": "old stone", "coffin": "old wooden box", "attack": "approach",
    "rotting": "very old", "rotten": "very old", "decayed": "weathered", "decaying flesh": "pale skin",
    "flesh": "skin", "wound": "mark", "wounds": "marks", "bleeding": "red-stained", "blood-soaked": "red-stained",
    "gore": "shadow", "gory": "dark", "severed": "lost", "corpses": "still figures", "drowned": "pale, wet",
    "hanged": "standing", "noose": "old rope", "fangs": "sharp teeth", "claws": "long nails",
    "burnt": "smoky", "skeleton": "old shape", "bones": "old sticks", "torture": "trouble", "suicide": "sad end",
    "cursed": "mysterious", "evil": "strange", "monster": "shadowy figure", "zombie": "pale figure",
}


def soften(prompt):
    out = prompt
    for k, v in SOFT_WORDS.items():
        out = re.sub(rf"\b{k}\b", v, out, flags=re.I)
    return out.replace("eerie but not gory", "mysterious, suspenseful, family friendly")


# ----------------------------------------------------------------- 3. voices
# Voice "set" for every kind of character: (pitch change in Hz, speed change in %)
AGE_VOICE = {"child": (30, 8), "young": (10, 4), "adult": (0, 0), "old": (-16, -14)}


def ghost_kind(gender, age):
    """female / old_female / male / child - each kind of ghost gets its own frightening sound."""
    if age == "child":
        return "child"
    if gender == "female":
        return "old_female" if age == "old" else "female"
    return "male"


def age_group(a):
    a = str(a).lower()
    if any(k in a for k in ("child", "kid", "boy", "girl", "baby")):
        return "child"
    if any(k in a for k in ("young", "teen", "youth")):
        return "young"
    if any(k in a for k in ("old", "elder", "aged", "grand")):
        return "old"
    return "adult"


class Voices:
    """Gives every character their own voice: different speaker, pitch and speed.
    Ghosts get a deep, echoing voice."""

    def __init__(self, lang, cast):
        self.L = LANGS[lang]
        self.map = {}
        used = {"male": 0, "female": 0}
        dup = {}
        nar_voice = self.L["narrator"][0]
        for c in cast.chars.values():
            g = "female" if c["gender"].startswith("f") else "male"
            ag = age_group(c["age"])
            pool = [v for v in self.L[g] if v != nar_voice] or self.L[g]
            voice = pool[used[g] % len(pool)]
            used[g] += 1
            k = (voice, ag)
            n = dup.get(k, 0)                 # same voice + same age twice -> nudge pitch
            dup[k] = n + 1
            pitch, rate = AGE_VOICE[ag]
            pitch += [0, -8, 8, -14, 14][n % 5]
            ghost = ghost_kind(g, ag) if c["kind"].startswith("ghost") else False
            if ghost:
                rate -= 10
            self.map[c["name"].lower()] = (voice, f"{rate:+d}%", f"{pitch:+d}Hz", ghost)
        # Gemini voices: never the same voice for two characters. Our recurring heroes ALWAYS keep their own
        # voice, in every episode (the listeners know them by their voice)
        self.gemini_map, taken = {}, {NARRATOR_GEMINI[0]}
        learned = series_voice_memory()
        for c in cast.chars.values():
            fv = SERIES_VOICES.get(c["name"].lower().strip()) or learned.get(c["name"].lower().strip())
            if fv and (fv in GEMINI_ALL["female"]) != c["gender"].startswith("f"):
                fv = None                             # a fixed voice never gives a woman a man's voice (or back)
            if fv and fv not in taken:
                self.gemini_map[c["name"].lower()] = fv
                taken.add(fv)
        for c in cast.chars.values():
            if c["name"].lower() in self.gemini_map:
                continue
            g = "female" if c["gender"].startswith("f") else "male"
            ag = age_group(c["age"])
            if c["kind"].startswith("ghost"):
                pool = GHOST_POOL[ghost_kind(g, ag)]
            else:
                pool = GEMINI_POOL[(g, ag)] + [v for k, vs in GEMINI_POOL.items() if k[0] == g for v in vs]
            pool = pool + GEMINI_ALL[g]                  # if the pool is used up: any other voice of that gender
            self.gemini_map[c["name"].lower()] = next((v for v in pool if v not in taken), pool[0])
            taken.add(self.gemini_map[c["name"].lower()])
        # free voice model (Indic Parler-TTS): each character its own speaker / pitch
        self.parler_map = extras.parler_cast(
            [(c["name"], c["gender"], age_group(c["age"]), c["kind"].startswith("ghost")) for c in cast.chars.values()],
            lang, "male")
        self.cast = cast

    def for_speaker(self, speaker):
        s = ascii_text(speaker).lower()
        if not s or s.startswith("narrat"):
            v, r, p = self.L["narrator"]
            return v, r, p, False
        c = self.cast.find(s)
        if c:
            return self.map[c["name"].lower()]
        v, r, p = self.L["narrator"]
        return v, r, p, False


# ---------- Gemini voices: real-sounding, acted from written directions
GEMINI_TTS_OFF = False
GEMINI_POOL = {   # prebuilt Gemini voices for each kind of character (first free one is used)
    ("male", "child"): ["Puck", "Achird"], ("male", "young"): ["Fenrir", "Zubenelgenubi", "Sadachbia"],
    ("male", "adult"): ["Orus", "Iapetus", "Alnilam", "Schedar", "Umbriel"],
    ("male", "old"): ["Rasalgethi", "Sadaltager", "Algenib"],
    ("female", "child"): ["Leda", "Laomedeia"], ("female", "young"): ["Zephyr", "Aoede", "Despina"],
    ("female", "adult"): ["Kore", "Callirrhoe", "Erinome", "Sulafat"],
    ("female", "old"): ["Gacrux", "Pulcherrima", "Autonoe"],
}
GEMINI_VOICES = {k: v[0] for k, v in GEMINI_POOL.items()}
# the fixed voices of our series characters (the same in every episode; never the storyteller's voice)
SERIES_VOICE_FILE = os.path.join(HERE, "assets", "series_voices.json")


def series_voice_memory():
    """v115: the voices our series' characters had in earlier episodes ({name: voice}) - for THIS series only"""
    sp = str(STATE.get("special") or "")
    if not sp or env("SERIES_VOICE_MEMORY") == "0":
        return {}
    d = _jload(SERIES_VOICE_FILE, {}) if "_jload" in globals() else {}
    return (d.get(sp) or {}) if isinstance(d, dict) else {}


def series_voice_remember(voices):
    """after an episode: every character of this series keeps the voice it had (the narrator too stays fixed)"""
    sp = str(STATE.get("special") or "")
    if not sp or MOCK or env("SERIES_VOICE_MEMORY") == "0":
        return
    d = _jload(SERIES_VOICE_FILE, {})
    d = d if isinstance(d, dict) else {}
    mem = d.setdefault(sp, {})
    for name, v in (getattr(voices, "gemini_map", {}) or {}).items():
        mem.setdefault(name, v)
    _jsave(SERIES_VOICE_FILE, d)
    push_now([SERIES_VOICE_FILE], "series voices remembered")


SERIES_VOICES = {"bhairab thakur": "Rasalgethi", "bhairab": "Rasalgethi", "paltu": "Fenrir",
                 "taranath": "Sadaltager", "kishori": "Zubenelgenubi", "nilkantha": "Charon", "bapi": "Sadachbia",
                 "madhusundari": "Vindemiatrix", "sadhu": "Algieba", "matu pagli": "Gacrux",
                 "karna pishachini": "Achernar", "the karna pishachini": "Achernar", "pishachini": "Achernar"}
GEMINI_ALL = {"male": ["Orus", "Iapetus", "Alnilam", "Schedar", "Umbriel", "Fenrir", "Zubenelgenubi", "Sadachbia",
                       "Rasalgethi", "Sadaltager", "Puck", "Achird", "Charon", "Algieba", "Enceladus", "Algenib"],
              "female": ["Kore", "Callirrhoe", "Erinome", "Sulafat", "Zephyr", "Aoede", "Despina", "Gacrux",
                         "Pulcherrima", "Autonoe", "Leda", "Laomedeia", "Vindemiatrix", "Achernar"]}
GHOST_POOL = {"female": ["Vindemiatrix", "Achernar"], "old_female": ["Gacrux", "Pulcherrima"],
              "male": ["Enceladus", "Algieba"], "child": ["Laomedeia", "Leda"]}
GHOST_WORDS = {
    "female": "a terrifying FEMALE ghost (a chudail / shankchunni): a cold, shrill, breathy woman's voice that wavers "
              "and hisses, sometimes dropping into a slow cruel whisper, and bursting into a harsh, piercing, blood-curdling laugh",
    "old_female": "a terrifying OLD WOMAN ghost (a witch-like crone): a cracked, rasping, trembling old woman's voice, "
                  "slow and spiteful, with a shrill, cracked, terrifying cackle",
    "male": "a terrifying MALE ghost (a pishach / brahmadaitya): a deep, hollow, growling man's voice, slow and heavy, "
            "as if from the bottom of a well, with a booming, harsh, evil laugh",
    "child": "an eerie dead CHILD ghost: a soft, sing-song, innocent child's voice that is deeply wrong and cold, "
             "with a cold, piercing giggle that turns into a shrill laugh",
}
AGE_WORDS = {"child": "a small child of about eight", "young": "a young person in their early twenties",
             "adult": "an adult of about forty", "old": "a very old person in their late seventies, with a tired, slightly shaky, aged voice"}
EMOTION_WORDS = {
    "normal": "naturally", "calm": "calmly and softly", "whisper": "in a frightened whisper, very quietly",
    "scared": "scared, breath short, voice shaking a little", "shout": "calling out loudly in fear",
    "angry": "angrily, sharply", "sad": "sadly, slowly, with a heavy heart", "crying": "while crying and sobbing",
    "eerie": "in a low, mysterious voice", "happy": "happily", "excited": "excitedly", "laughing": "laughing",
}
# owner 29 Nov 2026: "the voice sounds like stage drama - make it realistic, the storyteller grave". The storyteller
# never gets the characters' big emotions (an 'eerie'/'scared' line used to send him 'terrified, breathing fast,
# voice trembling'): his feelings are small and held back, and the characters act like real people, not on a stage.
NARRATOR_FEEL = {
    "normal": "plainly and gravely, like telling a true incident", "calm": "quietly, gravely",
    "whisper": "lower and quieter, close to the listener", "scared": "quietly, with held-back tension",
    "shout": "firmly, a little louder - never shouting", "angry": "firmly, gravely", "sad": "slowly, with quiet heaviness",
    "crying": "slowly, with a heavy, saddened voice", "eerie": "low, slow and grave", "happy": "warmly",
    "excited": "a little quicker, still grave", "laughing": "with a faint smile in the voice",
}
REAL_SUFFIX = "like a real person in that moment, not stage acting"
NARRATOR_TAGS = re.compile(r"<\s*(?:gasp\w*|scream\w*|laugh\w*|giggl\w*|sob\w*|cry\w*|shout\w*|groan\w*|moan\w*|"
                           r"shriek\w*|pant\w*|howl\w*)\s*>", re.I)


def line_feel(ln, narrator):
    """how ONE line is to be said: the storyteller grave and held back, a character real (never theatrical)"""
    emo = str(ln.get("emotion", "normal")).lower()
    if narrator and env("REAL_VOICE") != "0":
        return NARRATOR_FEEL.get(emo, NARRATOR_FEEL["normal"])
    feel = EMOTION_WORDS.get(emo, "naturally") + (f", {ln.get('delivery')}" if ln.get("delivery") else "")
    return feel + (", " + REAL_SUFFIX if env("REAL_VOICE") != "0" else "")


def narrator_text(text):
    """the storyteller does not gasp, scream or sob (those sounds belong to the characters)"""
    return re.sub(r"\s{2,}", " ", NARRATOR_TAGS.sub(" ", str(text))).strip() if env("REAL_VOICE") != "0" else text


NARRATOR_GEMINI = ((os.environ.get("NARRATOR_VOICE") or "Algenib").strip(),
                   "the storyteller: a deep, heavy, grave, low male voice with a little gravel - a man in his fifties "
                   "quietly telling a true incident late at night. Natural, conversational speech, steady and a "
                   "little slow, every word clear. NOT theatrical, NOT sing-song, NOT like jatra or stage drama: no "
                   "musical rise and fall, no exaggerated stress, no singing tone")
GHOST_GEMINI = ("Enceladus", "a ghost: a hollow, breathy, cold, slow, otherworldly whispering voice")
try:                                                 # 24 Nov 2026: THE narration style, measured from the approved
    import voice_style as _VS                        # reference recordings (assets/voice_style_profile.json, locked)
    _VSP = _VS.profile()
    if _VSP and env("VOICE_STYLE") != "0":
        NARRATOR_GEMINI = (NARRATOR_GEMINI[0], NARRATOR_GEMINI[1] + ". " + (_VSP.get("direction_short") or ""))
except Exception:
    _VSP = None
NARR_WAVS = []                                       # the narrator's clean lines of this video (for the style check)
NARR_TEMPO = [1.0]                                   # the narrator's speed change to the reference style (0.9-1.06)


def gemini_persona(voices, speaker, revealed=True):
    """(voice, who) for a speaker. A woman ALWAYS gets a woman's voice - checked here once more at the very end."""
    v, who = _gemini_persona(voices, speaker, revealed)
    s = ascii_text(speaker).lower()
    c = voices.cast.find(s) if s and not s.startswith("narrat") else None
    woman = (c is not None and c["gender"].startswith("f")) or (
        c is None and str(speaker or "").strip() and not s.startswith("narrat") and is_woman({"name": str(speaker)}))
    if woman and v not in GEMINI_ALL["female"]:
        ghost = c is not None and c["kind"].startswith("ghost")
        pool = (GHOST_POOL["female"] if ghost else []) + GEMINI_ALL["female"]
        used = set(getattr(voices, "gemini_map", {}).values())
        v = next((x for x in pool if x not in used), pool[0])
        if c is not None:
            voices.gemini_map[c["name"].lower()] = v
        nm = c["name"] if c is not None else str(speaker)
        who = f"{AGE_WORDS[age_group(c['age']) if c is not None else 'adult']} (woman named {nm}), a real person, natural and believable"
        log(f"    voice check: {nm} is a woman - given the woman's voice {v}")
    return v, who


def female_feel(feel):
    """A woman's line never carries a man's direction ('deep, growling, hollow male voice' made a female spirit
    sound like a man): those words are taken out and 'a woman's voice' is said clearly."""
    f = re.sub(r"(?i)\b(?:deep|deeper|growl\w*|baritone|bass|booming|hollow|gravel\w*|husky|male|man's|masculine|"
               r"like a man|low-pitched|low pitched)\b", "", str(feel or ""))
    f = re.sub(r"\s*,\s*(?:,\s*)+", ", ", f).strip(" ,;")
    return (f + ", " if f else "") + "clearly a WOMAN'S voice (female)"


def _gemini_persona(voices, speaker, revealed=True):
    s = ascii_text(speaker).lower()
    c = voices.cast.find(s) if s and not s.startswith("narrat") else None
    if not c:
        return NARRATOR_GEMINI
    if c["kind"].startswith("ghost"):
        g = "female" if c["gender"].startswith("f") else "male"
        ag = age_group(c["age"])
        gk = ghost_kind(g, ag)
        voice = voices.gemini_map.get(c["name"].lower(), GHOST_POOL[gk][0])
        who = f"{AGE_WORDS[ag]} ({'woman' if g == 'female' else 'man'} named {c['name']})"
        if not revealed:                       # nobody knows yet: a completely normal, real person
            return voice, f"{who}, a real person, natural and believable"
        return voice, (f"{who} - the listeners now know this is a ghost: the same natural human voice (never "
                       "robotic, no hissing, no growling), a little lower, slower, heavier and cold, very calm")
    g = "female" if c["gender"].startswith("f") else "male"
    ag = age_group(c["age"])
    voice = voices.gemini_map.get(c["name"].lower(), GEMINI_VOICES[(g, ag)])
    st_ = str(c.get("speech_style") or "").lower()
    dialect_note = ""
    if "non_bengali" in st_ or any(h in f"{c.get('name', '')} {c.get('look', '')}".lower() for h in NON_BENGALI_HINTS):
        dialect_note = ", speaking Bengali with a natural Hindi-speaker accent and Hindi-mixed phrasing"
    elif "rural" in st_:
        dialect_note = ", speaking authentic rural Bengal village dialect"
    return voice, f"{AGE_WORDS[ag]} ({'woman' if g == 'female' else 'man'} named {c['name']}){dialect_note}, a real person, natural and believable"


def gemini_keys():
    """All configured Gemini TTS keys (GEMINI_TTS_KEY + GEMINI_TTS_KEY_2..6)."""
    return list(dict.fromkeys(
        k for k in (
            env("GEMINI_TTS_KEY"), env("GEMINI_TTS_KEY_2"), env("GEMINI_TTS_KEY_3"),
            env("GEMINI_TTS_KEY_4"), env("GEMINI_TTS_KEY_5"), env("GEMINI_TTS_KEY_6"),
        ) if k
    ))


GEMINI_KEY_NOW = 0
GEMINI_CACHE = {}          # (scene, line) -> finished Gemini wav, made before the video is put together
GEMINI_READY = False       # True once the whole story was voiced by Gemini


def _gemini_429(r):
    """Read a 'limit reached' answer: returns ('day' | 'minute', seconds to wait)."""
    txt = r.text
    wait = 30.0
    m = re.search(r'"retryDelay"\s*:\s*"([\d.]+)s"', txt)
    if m:
        wait = float(m.group(1))
    kind = "day" if re.search(r"PerDay|per_day|daily", txt, re.I) else "minute"
    return kind, wait


def gemini_line(text, persona, emotion, lang, out_wav, delivery=""):
    """One line performed by Gemini's expressive voice (3.8 Flash TTS first): the character's own voice,
    the emotion, the exact delivery, sound tags like <sigh>/<gasp>, and correct pronunciation."""
    if MOCK or env("USE_GEMINI_VOICE") == "0" or extras.TTS_STATE["off"]:
        return False
    voice, who = persona
    how = line_feel({"emotion": emotion}, str(who).startswith("the storyteller"))
    if str(who).startswith("the storyteller"):
        text = narrator_text(text)
    if voice in GEMINI_ALL["female"]:
        how, delivery = female_feel(f"{how}, {delivery}" if delivery else how), ""
    style = f"Character: {who}. Emotion: {how}. " + (f"Delivery: {delivery}. " if delivery else "") + extras.PRONOUNCE[lang]
    return extras.tts_gemini(text, voice, style, LANGS[lang]["name"], out_wav, SR)


def parler_persona(voices, speaker, lang):
    s = ascii_text(speaker).lower()
    c = voices.cast.find(s) if s and not s.startswith("narrat") else None
    if not c:   # storyteller: deep, steady male voice
        return (extras.PARLER_SPK.get(lang, extras.PARLER_SPK["bn"])["male"][0], "a deep, low-pitched", "moderate")
    return voices.parler_map.get(c["name"].lower(), ("Arjun", "a moderate-pitched", "moderate"))


def prepare_free_voices(todo, voices, lang, max_minutes=None, keep=False):
    """Whole story with the free voice model (runs on GitHub, no daily limit). All lines or none."""
    global GEMINI_READY
    if MOCK:
        return False
    if not (extras.parler_ok() and extras.ensure_parler()):
        if keep:
            log("  free voice model not available - the last lines get the plain Google backup voice")
            return False
        return no_voice()
    max_minutes = min(max_minutes or int(env("FREE_VOICE_MINUTES") or 200), max(10, job_minutes_left() - 75))
    log(f"Free voice model for all {len(todo)} lines (slow - the post may be a little late)")
    t0 = time.time()
    for k, (i, j, ln) in enumerate(todo):
        if time.time() - t0 > max_minutes * 60:
            log("  free voice model too slow today")
            break
        p = os.path.join(WORK, f"g_{i:02d}_{j:02d}.wav")
        if not extras.parler_line(str(ln["text"]), parler_persona(voices, ln.get("speaker", "narrator"), lang),
                                  ln.get("emotion", "normal"), p, SR):
            log(f"  free voice model stopped at line {k + 1}/{len(todo)}")
            break
        GEMINI_CACHE[(i, j)] = p
        if k == 0 or (k + 1) % 5 == 0:
            log(f"  free voice: {k + 1}/{len(todo)} lines done ({(time.time() - t0) / 60:.1f} min)")
    else:
        GEMINI_READY = True
        log(f"  all lines voiced by the free model in {(time.time() - t0) / 60:.1f} min")
        return True
    if keep and env("ALLOW_MICROSOFT") != "1":
        # some lines are still without a good voice: rather post on time with the plain backup voice for those.
        # A character the free model did not finish gets the plain voice for ALL its lines (no change mid-story).
        spk = lambda ln: str(ln.get("speaker", "narrator")).lower()
        unfinished = {spk(ln) for (i, j, ln) in todo if (i, j) not in GEMINI_CACHE}
        for (i, j, ln) in todo:
            if spk(ln) in unfinished:
                GEMINI_CACHE.pop((i, j), None)
        log(f"  {', '.join(sorted(unfinished))}: the plain Google backup voice for all their lines (no Microsoft)")
        return False
    GEMINI_CACHE.clear()
    return no_voice()


def no_voice():
    """No good voice today: no robotic Microsoft voice (unless ALLOW_MICROSOFT=1) - skip this video."""
    if env("ALLOW_MICROSOFT") == "1":
        log("  using Microsoft voices for the whole video")
        return False
    log("STOPPED: no expressive voice available today (Gemini free limit used up and the free voice model "
        "failed). Nothing was posted - the next run will try again. (Microsoft voices are switched off.)")
    extras.telegram("⚠️ Daily Horror Story: today's voices could not be made (Gemini limit over, free voice model failed) "
                    "- this video was skipped. The next run will try again.")
    sys.exit(0)


class NoGoodVoice(Exception):
    """A teaser / the Amavasya special could not get a good voice for every character: it is skipped - a horror
    story is never told in the robotic free voice."""


VOICE_CONTEXT = ["main"]      # "main" (the 2 PM / 8 PM story), "teaser" or "amavasya"
HIDDEN_PICS = []              # pictures of this story with its ghost hidden in them (weekly 'spot the ghost')
NOON_NEED = [0]               # Gemini voice requests today's 2 PM story will need (known once it is written)
VOICE_SAMPLES = os.path.join(HERE, "assets", "voice_samples")    # v72: a few raw Gemini recordings + their text


def estimate_requests(story):
    """About how many Gemini voice requests a written story needs: one character per request, up to 16 lines /
    1900 letters each (+1 for the opening and ending lines)."""
    per = {}
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            s = str(ln.get("speaker", "narrator")).lower()
            s = "narrator" if s.startswith("narrat") else s
            c, n = per.get(s, (0, 0))
            per[s] = (c + len(extras.strip_tags(str(ln.get("text", "")))), n + 1)
    return sum(max(-(-c // 1700), -(-n // 9), 1) for c, n in per.values()) + 3    # (+ lines asked again)


THEME_PL_EN = {"gram": "Village Ghost Stories", "shohor": "City Horror Stories", "jayga": "Haunted Places",
               "sotti": "Horror Experiences", "classic": "Classic Horror Stories", "rail": "Railway Horror Stories",
               "hospital": "Hospital Horror Stories", "hostel": "Hostel Horror Stories", "highway": "Highway Horror Stories",
               "jongol": "Forest Horror Stories", "manosik": "Psychological Suspense", "lokkotha": "Bengal Folklore Horror",
               "digital": "Mobile Phone Horror", "office": "Night Shift Horror", "nodi": "River Ghost Stories",
               "biye": "Wedding House Horror", "pahar": "Hill Station Horror"}


def theme_playlist(lang, cat, special, festival, true_story):
    """YouTube: stories grouped by theme, so people play one after another (a binge, not one video)."""
    if true_story:
        return ("আপনাদের পাঠানো সত্য ঘটনা | True Stories from Viewers" if lang == "bn"
                else "आपकी भेजी सच्ची घटनाएँ | True Stories from Viewers")
    if special == "amavasya":
        return "অমাবস্যার রাতের গল্প | Amavasya Night Horror" if lang == "bn" else "अमावस्या की रात | Amavasya Night Horror"
    if festival:
        return "উৎসবের রাতের ভূতের গল্প | Festival Horror Specials" if lang == "bn" else "त्योहार स्पेशल | Festival Horror"
    if special in SERIES_IDS or cat not in THEME_PL_EN:
        return ""                                     # (these series already have their own playlist)
    name = HORROR_CATS.get(cat, {}).get(lang, "")
    return f"{name} | {THEME_PL_EN[cat]}" if name else ""


def voice_reserve():
    """Gemini's free day starts again at about 1:30 PM. The MAIN stories come first: a teaser or the Amavasya
    special may only use what is left after the share kept for the next 2 PM story (the rest of a teaser /
    special then gets the Chirp voice) - so the 2 PM story is not late every day."""
    ctx = VOICE_CONTEXT[0]
    if ctx not in ("teaser", "amavasya"):
        # THE 8 PM STORY (10 Nov 2026): Gemini's day runs from 1:30 PM to 1:30 PM - the same day must still voice
        # tomorrow morning's teasers and tomorrow's 2 PM story (made in the morning, before the next reset). So the
        # night story keeps an explicit share for them instead of a guess.
        try:
            night = (ctx == "main" and STATE.get("slot_hour") == EVENING and env("MODE") != "amavasya"
                     and extras.seconds_until_reset() > 12 * 3600)
        except Exception:
            night = False
        if night:
            n_k = max(1, len(extras.tts_keys()))
            try:
                return max(0, int(env("TTS_KEEP_FOR_NOON") or (18 * n_k)))
            except ValueError:
                return 18 * n_k
        return 0
    if env("TTS_RESERVE"):
        try:
            return int(env("TTS_RESERVE"))
        except ValueError:
            pass
    if ctx == "teaser" and NOON_NEED[0]:
        return NOON_NEED[0] + 1
    return 18                                         # the next 2 PM story (~14) + its morning teasers


def split_sentences(text):
    """'আমি জানি। তুমি যাও!' -> ['আমি জানি।', 'তুমি যাও!'] (very short pieces stay with their neighbour)."""
    parts = [x.strip() for x in re.split(r"(?<=[।!?])\s+(?=\S)", str(text).strip()) if x.strip()]
    out = []
    for x in parts:
        if out and (len(extras.strip_tags(x)) < 8 or len(extras.strip_tags(out[-1])) < 8):
            out[-1] = out[-1] + " " + x
        else:
            out.append(x)
    return out or [str(text)]


def sentence_items(items):
    """EVERY SENTENCE IS ITS OWN TURN in a multi-line recording (8 Nov 2026): the pause between two sentences of
    one line was as long as the pause between two lines, so a cut could land between them - the line ended
    half-way and its last sentence was heard in the next scene. Now every long pause in a recording is a real
    turn end; the sentences of a line are joined again afterwards. Returns (turn items, {line out: its turns})."""
    out, parts = [], {}
    for it in items:
        sents = split_sentences(it["text"])
        it["line"] = it["out"]                        # (v69: the batch keeps whole lines; see extras.tts_gemini_batch)
        if len(sents) <= 1:
            out.append(it)
            continue
        subs = []
        for k, s in enumerate(sents):
            sub = dict(it)
            sub.update(text=s, plain=extras.strip_tags(s), out=f"{it['out']}.s{k}.wav", line=it["out"])
            subs.append(sub)
        parts[it["out"]] = subs
        out += subs
    return out, parts


def join_sentences(parts, gap=0.22):
    """The sentences of a line back into the line's own voice file (a short natural breath between them)."""
    np = _np()
    for line_out, subs in parts.items():
        if os.path.exists(line_out) and os.path.getsize(line_out) > 2000:
            continue
        if not all(os.path.exists(s["out"]) and os.path.getsize(s["out"]) > 2000 for s in subs):
            continue
        try:
            waves = [read_wav(s["out"]) for s in subs]
            pause = np.zeros(int(SR * gap), dtype=waves[0].dtype)
            whole = waves[0]
            for w in waves[1:]:
                whole = np.concatenate([whole, pause, w])
            write_wav(line_out, whole)
        except Exception as e:
            log("    a line could not be joined:", str(e)[:100])
        for s in subs:
            if os.path.exists(s["out"]):
                os.remove(s["out"])


def prepare_gemini_voices(scenes, voices, lang, max_minutes=45):
    """Voice the WHOLE story with Gemini before the video is made. If Gemini cannot finish every line
    (time or daily limit), the lines it made are kept and only the rest get a backup voice."""
    global GEMINI_READY
    if MOCK:
        return False
    todo = [(i, j, ln) for i, s in enumerate(scenes) for j, ln in enumerate(s.get("lines") or [])
            if str(ln.get("text", "")).strip()]
    if not extras.tts_keys() or env("USE_GEMINI_VOICE") == "0":
        extras.TTS_STATE["off"] = True
        return prepare_free_voices(todo, voices, lang)
    # ONE VOICE PER CHARACTER, ALWAYS: the voices are made character by character (the storyteller first, then
    # the people with the most lines). If Gemini's free limit ends part-way, every character it finished keeps
    # the Gemini voice for the WHOLE story and the remaining characters get the backup voice for ALL their lines -
    # a person's voice never changes in the middle of the story.
    def _who(ln):
        s = str(ln.get("speaker", "narrator")).lower()
        return "narrator" if s.startswith("narrat") else s
    count = {}
    for (_i, _j, ln) in todo:
        count[_who(ln)] = count.get(_who(ln), 0) + 1
    order = sorted(count, key=lambda s: (s != "narrator", -count[s]))
    todo = sorted(todo, key=lambda t: (order.index(_who(t[2])), t[0], t[1]))
    log(f"Expressive voices for all {len(todo)} lines, character by character: "
        + ", ".join(f"{s} {count[s]}" for s in order))
    items = []
    for (i, j, ln) in todo:
        voice, who = gemini_persona(voices, ln.get("speaker", "narrator"), ln.get("_revealed", True))
        nar_ = str(ln.get("speaker", "narrator")).lower().startswith("narrat")
        feel = line_feel(ln, nar_)
        if voice in GEMINI_ALL["female"]:
            feel = female_feel(feel)
        items.append({"text": narrator_text(extras.performed(ln)) if nar_ else extras.performed(ln), "plain": extras.strip_tags(str(ln["text"])), "voice": voice,
                      "who": who, "feel": feel, "spk": voice, "out": os.path.join(WORK, f"g_{i:02d}_{j:02d}.wav"),
                      "lang": lang})
    try:                                              # who speaks with which voice (to check women / men at a glance)
        vv = {}
        for (_i, _j, ln), it in zip(todo, items):
            vv.setdefault(_who(ln), (it["voice"], "woman" if it["voice"] in GEMINI_ALL["female"] else "man"))
        log("  voices: " + ", ".join(f"{k} = {v} ({g})" for k, (v, g) in vv.items()))
    except Exception:
        pass
    # ONLY GEMINI VOICES IN HORROR (no free / backup voice - it kills the feel). Planned by today's free limit:
    # as many WHOLE characters as fit go now (storyteller first); if some do not fit, the run waits for Google's
    # daily reset (about 1:30 PM India time) when that is near, and voices them then.
    made = lambda it: os.path.exists(it["out"]) and os.path.getsize(it["out"]) > 2000
    pairs_of = lambda chars: [((i, j, ln), it) for (i, j, ln), it in zip(todo, items) if _who(ln) in chars]
    done_chars = set()

    def gemini_round(chars, no_reserve=False):
        keep = 0 if no_reserve else voice_reserve()
        left = max(0, extras.tts_budget_left(TTS_USAGE) - keep)
        if keep:
            log(f"  {keep} voice requests are kept for the next 2 PM story (and its teasers) - this "
                f"{'story' if VOICE_CONTEXT[0] == 'main' else VOICE_CONTEXT[0]} uses only the rest")
        # HOW FULL each request is made (11 Nov 2026). Google gives ~36 free requests a day for two stories and two
        # teasers, and EVERY recording is used now (nothing is thrown away for an uncertain line end - that cost so
        # many requests that whole stories fell back to the Chirp voice). Small recordings are cut apart most surely,
        # so: the SMALLEST size with which the whole cast fits into 4/5 of today's share; the rest is kept for a
        # broken recording and for making doubtful lines again one by one.
        need_of = lambda: {s: len(extras.tts_groups(sentence_items([it for _t, it in pairs_of({s})])[0])) for s in chars}
        # (v91b: back to the full range - you want EVERY story fully in the Gemini voice; a sentence that Gemini reads
        # twice is caught by its length and made again alone, see below)
        # Scale per-story voice budget across all configured free GEMINI_TTS_KEY keys (1..6).
        # With multiple keys, prefer 1 whole line per request (ZERO slicing -> ZERO mid-line voice cutoffs!).
        n_tts_keys = max(1, len(extras.tts_keys()))
        sizes_ = ((1, 420), (2, 620), (3, 820), (5, 1050), (8, 1300), (12, 1600))
        if env("TTS_MAX_PIECES"):
            sizes_ = tuple(x for x in sizes_ if x[0] <= int(env("TTS_MAX_PIECES"))) or sizes_[:1]
        real_left = left
        if VOICE_CONTEXT[0] == "main":
            default_cap = 16 if n_tts_keys == 1 else min(115, 18 * n_tts_keys)
            left = min(left, int(env("STORY_MAX_REQ") or default_cap))
        for n_, c_ in sizes_:
            extras.TTS_PLAN.update(pieces=n_, chars=c_)
            if n_ == 1:
                need = {s: len(pairs_of({s})) for s in chars}
            else:
                need = need_of()
            if sum(need.values()) <= int(left * 0.88):
                break
        total_need = sum(need.values())
        if total_need + 1 > left:
            left = min(real_left, total_need + 1)
        log(f"  this story may use {left} of the {real_left} free voice requests ({n_tts_keys} TTS key(s))")
        extras.TTS_SPARE[0] = max(0, left - total_need)
        del extras.SUSPECT[:]
        extras.SUSPECT_NEIGH.clear()
        if VOICE_CONTEXT[0] == "main" and env("VOICE_SAMPLES") != "0":
            extras.SAMPLE["dir"] = VOICE_SAMPLES
        single_mode = (extras.TTS_PLAN["pieces"] == 1)
        _mode_lbl = ("1 whole line per request - ZERO slicing!" if single_mode
                     else f"up to {extras.TTS_PLAN['pieces']} sentences / {extras.TTS_PLAN['chars']} letters per request")
        log(f"  today's free voice requests left: {left}; the whole cast needs {total_need} ({_mode_lbl})")
        gem = []
        for s in [x for x in order if x in chars]:    # one character after the other (the storyteller first)
            if extras.TTS_USED[0] + need[s] > left:
                continue                              # (a character is only begun when it can also be finished)
            gem.append(s)
            mine = [it for _t, it in pairs_of({s})]
            if single_mode:
                done_s = 0
                for idx_m, it in enumerate(mine):
                    if made(it):
                        done_s += 1
                        continue
                    if extras.TTS_USED[0] >= left or not extras.gemini_quota_left() or extras.TTS_STATE["off"]:
                        break
                    extras.TTS_USED[0] += 1
                    if extras.tts_gemini(it["text"], it["voice"], f"{it['who']}. {it['feel']}. "
                                         + extras.PRONOUNCE.get(lang, ""), LANGS[lang]["name"], it["out"], SR):
                        done_s += 1
                    if (idx_m + 1) % 10 == 0:
                        log(f"  {s}: {done_s}/{len(mine)} lines done ({extras.TTS_USED[0]} requests)")
            else:
                turns, parts = sentence_items(mine)
                try:
                    extras.tts_gemini_batch(turns, LANGS[lang]["name"], SR, max_requests=left)
                except Exception as e:                # never lose the video over the voices
                    log("  expressive voices stopped:", str(e)[:150])
                join_sentences(parts)
            for it in [it for it in mine if not made(it)]:   # a line still open: alone, while the share lasts
                if extras.TTS_USED[0] >= left or not extras.gemini_quota_left():
                    break
                extras.TTS_USED[0] += 1
                extras.tts_gemini(it["text"], it["voice"], f"{it['who']}. {it['feel']}. "
                                  + extras.PRONOUNCE.get(lang, ""), LANGS[lang]["name"], it["out"], SR)
            miss = sum(1 for it in mine if not made(it))
            log(f"  {s}: {len(mine) - miss}/{len(mine)} lines in the Gemini voice ({extras.TTS_USED[0]} of {left} requests used)")
        if len(gem) < len(chars):
            log("  no request left today for: " + ", ".join(s for s in order if s in chars and s not in gem))
        # the requests still left: the most doubtful lines (their length does not fit their words - maybe a sentence
        # of the neighbouring line got into them) are made again ALONE, the worst first. A line alone needs no cutting.
        by_out = {it["out"]: it for _t, it in pairs_of(set(gem))}
        fixed_n, seen_ = 0, set()

        def unit_of(ln_):
            """v102: the lines to make again TOGETHER. A line that came out too short lost words to the line next to
            it - made again alone, those words would be heard TWICE (once at the end of its neighbour, once in the
            new recording). So a short line is only made again together with its neighbours."""
            kind, nb = extras.SUSPECT_NEIGH.get(ln_, ("long", []))
            u = [ln_] + ([q for q in nb if q in by_out] if kind == "short" else [])
            return [q for q in dict.fromkeys(u) if q not in seen_]

        def remake(unit, maker, tag):
            outs = {}
            try:
                for q in unit:
                    it = by_out[q]
                    tmp_ = it["out"] + f".{tag}.wav"
                    if not (maker(it, tmp_) and os.path.exists(tmp_) and os.path.getsize(tmp_) > 2000):
                        raise RuntimeError("no recording")
                    outs[q] = tmp_
                for q, tmp_ in outs.items():         # all or nothing: never half a fix (that makes a repeat)
                    os.replace(tmp_, by_out[q]["out"])
                return len(unit)
            except Exception as e:
                log(f"  doubtful line(s) left as they were ({tag}):", str(e)[:100])
                return 0
            finally:
                for tmp_ in outs.values():
                    if os.path.exists(tmp_):
                        os.remove(tmp_)

        def gem_make(it, tmp_):
            extras.TTS_USED[0] += 1
            return extras.tts_gemini(it["text"], it["voice"], f"{it['who']}. {it['feel']}. "
                                     + extras.PRONOUNCE.get(lang, ""), LANGS[lang]["name"], tmp_, SR)

        for _dev, ln_ in sorted(extras.SUSPECT, key=lambda z: -z[0]):
            if extras.TTS_USED[0] >= left or not extras.gemini_quota_left() or extras.TTS_STATE["off"]:
                break
            if ln_ not in by_out or ln_ in seen_:
                continue
            unit = unit_of(ln_)
            if extras.TTS_USED[0] + len(unit) > left:
                continue                              # (not enough left for the whole unit: Chirp below)
            seen_.update(unit)
            fixed_n += remake(unit, gem_make, "alone")
        # v91: doubtful lines that are still left (no Gemini request free): in the Chirp voice of the same name -
        # a line alone can never come out twice (v102: a short line together with its neighbours)
        chirp_fixed = 0
        if extras.chirp_ok(TTS_USAGE) and env("SUSPECT_CHIRP") == "1":     # v113: never Chirp unless switched on
            for _dev, ln_ in sorted(extras.SUSPECT, key=lambda z: -z[0]):
                if ln_ in seen_ or ln_ not in by_out or _dev < 0.45:   # only a line clearly read twice / cut short
                    continue
                unit = unit_of(ln_)
                seen_.update(unit)
                chirp_fixed += remake(unit, lambda it, tmp_: extras.chirp_tts(it["plain"], it["voice"], tmp_, SR,
                                                                             TTS_USAGE, lang), "chirp")
            if chirp_fixed:
                log(f"  {chirp_fixed} doubtful line(s) made again in the Chirp voice (nothing heard twice)")
        log(f"  recordings cut with the machine reading: {extras.CUT_STATS[0]}, by the length of the words only: "
            f"{extras.CUT_STATS[1]}; doubtful lines: {len({l_ for _d, l_ in extras.SUSPECT})}, made again alone: {fixed_n}")
        if extras.SAMPLE.get("dir") and os.path.isdir(VOICE_SAMPLES):
            try:
                push_now([VOICE_SAMPLES], "voice samples for tuning")
            except Exception:
                pass
            extras.SAMPLE["dir"] = None
        try:
            extras.tts_budget_use(TTS_USAGE)
            push_now([TTS_USAGE], "voice limit used today")
        except Exception as e:
            log("  voice usage not saved:", str(e)[:100])
        full = {s for s in gem if all(made(it) for _t, it in pairs_of({s}))}
        for (i, j, ln), it in pairs_of(full):
            GEMINI_CACHE[(i, j)] = it["out"]
        return full

    done_chars |= gemini_round(set(order))
    waiting = [s for s in order if s not in done_chars]
    if (waiting and VOICE_CONTEXT[0] == "main" and env("BORROW_RESERVE") != "0" and not extras.TTS_STATE["off"]
            and extras.gemini_quota_left() and extras.tts_budget_left(TTS_USAGE) > 0):
        # v113 (your wish: EVERY voice Gemini, never Chirp): our own 'keep for the next story' share is borrowed
        # before any other voice is used - if the next story then runs short, it waits for Google's daily reset
        log(f"  {', '.join(waiting)}: the share kept for the next story is used, so they also get the Gemini voice")
        extras.TTS_STATE["off"] = False
        done_chars |= gemini_round(set(waiting), no_reserve=True)
        waiting = [s for s in order if s not in done_chars]
    if waiting:
        wait_s = extras.seconds_until_reset()
        room = job_minutes_left() * 60 - 75 * 60      # time still needed after the voices for the video itself
        if 0 < wait_s <= min(room, float(env("RESET_WAIT_MAX_MIN") or 240) * 60):
            log(f"  {', '.join(waiting)}: no free Gemini voice left today - waiting {wait_s / 60:.0f} min for Google's "
                "daily reset, so EVERY character gets the Gemini voice (the post may be a little late)")
            time.sleep(wait_s + 120)
            extras.DAY_OUT.clear()
            extras.HITS.clear()
            extras.TTS_STATE["off"] = False
            done_chars |= gemini_round(set(waiting))
            waiting = [s for s in order if s not in done_chars]
    extras.TTS_STATE["off"] = True
    log(f"  Gemini voiced {len(done_chars)} characters completely ({', '.join(sorted(done_chars)) or '-'})")
    if waiting and extras.chirp_ok(TTS_USAGE):         # Google's Chirp 3 HD voice of the SAME name (1 line = 1 request)
        used0 = extras.chirp_used(TTS_USAGE)
        for s in [x for x in order if x in waiting]:
            mine = pairs_of({s})
            # (10 Nov 2026) Gemini made nearly all of this character and only 1-2 lines are open: ONLY those lines get
            # the Chirp voice of the same name - before, 20 good Gemini lines were thrown away for one open line
            gap = [x for x in mine if not made(x[1])]
            few = 0 < len(gap) < len(mine) and len(gap) <= max(2, len(mine) // 7)
            part = gap if few else mine
            ok = all(extras.chirp_tts(it["plain"], it["voice"], it["out"], SR, TTS_USAGE, lang) for _t, it in part)
            if ok:                                     # (else the whole character, so one person keeps one voice)
                for (i, j, _ln), it in mine:
                    GEMINI_CACHE[(i, j)] = it["out"]
                done_chars.add(s)
                log(f"  {s}: {'only ' + str(len(part)) + ' of' if few else 'all'} {len(mine)} lines in the Chirp voice "
                    f"({mine[0][1]['voice']})" + (" - the rest is Gemini" if few else ""))
            else:
                for _t, it in mine:
                    if os.path.exists(it["out"]):
                        os.remove(it["out"])
                break                                  # Chirp stopped: the rest is decided below
        waiting = [s for s in order if s not in done_chars]
        spent = extras.chirp_used(TTS_USAGE) - used0
        if spent:
            STATE["chirp_used"] = True                 # (the length is learned from Gemini-only videos)
            extras.note(f"Gemini-র দিনের গলা শেষ হওয়ায় Chirp গলা নিল: {spent} অক্ষর "
                        f"(এই মাসে মোট {extras.chirp_used(TTS_USAGE)} / {env('CHIRP_MONTH_CAP') or 900000})")
            try:
                push_now([TTS_USAGE], "chirp voice used")
            except Exception:
                pass
    if waiting and VOICE_CONTEXT[0] in ("teaser", "amavasya"):
        raise NoGoodVoice(", ".join(waiting))         # never the robotic free voice in a teaser / special
    if waiting:
        rest = [(i, j, ln) for (i, j, ln) in todo if _who(ln) in waiting]
        extras.note(f"Gemini গলা না পাওয়ায় ফ্রি গলা পেয়েছে: {', '.join(waiting)}")
        log(f"  EMERGENCY: {', '.join(waiting)} could not get a Gemini voice today - the free voice for them, so the "
            "video is not lost")
        extras.telegram(f"⚠️ Daily Horror Story: Gemini's free voice limit was not enough today - {', '.join(waiting)} "
                        "got the free voice in this video.")
        prepare_free_voices(rest, voices, lang, keep=True)
    if env("TWICE_CHECK") != "0":                     # v104: the finished voices are listened to - nothing twice
        try:
            story_order = [z for z in sorted(zip(todo, items), key=lambda z: (z[0][0], z[0][1])) if made(z[1])]
            lines_ = [{"out": it["out"], "plain": it["plain"], "voice": it["voice"]} for _t, it in story_order]
            gem_again = [0]

            def remake_(k):
                """one line made again ALONE: Gemini while today's share allows (at most 4), else Chirp"""
                it = story_order[k][1]
                tmp_ = it["out"] + ".again.wav"
                ok_ = False
                try:
                    if (extras.tts_keys() and extras.gemini_quota_left() and gem_again[0] < int(env("TWICE_GEM_MAX") or 18)
                            and extras.tts_budget_left(TTS_USAGE) - extras.TTS_USED[0] > 0):
                        gem_again[0] += 1
                        off_ = extras.TTS_STATE["off"]
                        extras.TTS_STATE["off"] = False
                        extras.TTS_USED[0] += 1
                        try:
                            ok_ = extras.tts_gemini(it["text"], it["voice"], f"{it['who']}. {it['feel']}. "
                                                    + extras.PRONOUNCE.get(lang, ""), LANGS[lang]["name"], tmp_, SR,
                                                    max_tries=1)
                        finally:
                            extras.TTS_STATE["off"] = off_ or extras.TTS_STATE["off"]
                    if not ok_ and extras.chirp_ok(TTS_USAGE) and env("VERIFY_CHIRP") == "1":   # (v113: off)
                        ok_ = extras.chirp_tts(it["plain"], it["voice"], tmp_, SR, TTS_USAGE, lang)
                    if ok_ and os.path.exists(tmp_) and os.path.getsize(tmp_) > 2000:
                        os.replace(tmp_, it["out"])
                        return True
                    return False
                finally:
                    if os.path.exists(tmp_):
                        os.remove(tmp_)
            extras.voice_verify(lines_, LANGS[lang]["name"], remake_)
            if extras.TTS_USED[0]:
                extras.tts_budget_use(TTS_USAGE)
        except Exception as e:
            log("  twice-check skipped:", str(e)[:120])
    try:
        series_voice_remember(voices)
    except Exception as e:
        log("  series voices not remembered:", str(e)[:100])
    GEMINI_READY = all((i, j) in GEMINI_CACHE for (i, j, _ln) in todo)
    STATE["all_gemini"] = GEMINI_READY and not waiting    # every line in the Gemini voice (the length can be learned)
    return GEMINI_READY


async def _edge(text, voice, rate, pitch, out, volume="+0%"):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, volume=volume).save(out)


# how each emotion changes the voice: (speed %, pitch Hz, volume %, extra sound filter)
EMOTION_VOICE = {
    "normal": (0, 0, 0, ""),
    "calm": (-2, -2, -5, ""),
    "whisper": (-10, -6, -35, "highpass=f=180"),
    "scared": (12, 12, 5, ""),
    "shout": (8, 22, 25, "acompressor=threshold=0.2:ratio=4,volume=1.3"),
    "angry": (5, -6, 20, "acompressor=threshold=0.25:ratio=3"),
    "sad": (-14, -10, -10, ""),
    "crying": (-10, 6, -5, ""),
    "eerie": (-6, -8, -5, ""),
}


def _add(a, b, unit):
    return f"{int(str(a).rstrip(unit).replace('+', '') or 0) + b:+d}{unit}"


GHOST_FX = {
    # a woman's ghost stays a WOMAN: wavering voice + a shrill hiss above it + a backwards "breath" before each word
    "female": ("[a]asetrate=44100*0.94,aresample=44100,atempo=1.064,vibrato=f=6:d=0.5[main];"
               "[b]asetrate=44100*1.32,aresample=44100,atempo=0.758,highpass=f=2500,volume=0.42,adelay=60[high];"
               "[c]areverse,aecho=0.8:0.6:280:0.5,areverse,volume=0.38[pre]"),
    "old_female": ("[a]asetrate=44100*0.9,aresample=44100,atempo=1.111,tremolo=f=7:d=0.45[main];"
                   "[b]asetrate=44100*1.25,aresample=44100,atempo=0.8,highpass=f=2200,volume=0.35,adelay=80[high];"
                   "[c]areverse,aecho=0.8:0.6:300:0.5,areverse,volume=0.35[pre]"),
    # a man's ghost: very deep, slow, trembling, with a growl underneath
    "male": ("[a]asetrate=44100*0.76,aresample=44100,atempo=1.18,vibrato=f=4.5:d=0.35[main];"
             "[b]asetrate=44100*1.08,aresample=44100,atempo=0.83,highpass=f=1800,volume=0.35,adelay=70[high];"
             "[c]asetrate=44100*0.6,aresample=44100,atempo=1.5,lowpass=f=700,volume=0.65,adelay=20[pre]"),
    # a child's ghost: innocent and wrong - slightly higher, sing-song wobble, a whisper and a backwards echo
    "child": ("[a]asetrate=44100*1.05,aresample=44100,atempo=0.952,vibrato=f=5:d=0.3[main];"
              "[b]asetrate=44100*1.2,aresample=44100,atempo=0.833,highpass=f=2000,volume=0.35,adelay=90[high];"
              "[c]areverse,aecho=0.8:0.7:350:0.55,areverse,volume=0.4[pre]"),
}


GHOST_DEPTH = {"male": 0.86, "female": 0.92, "old_female": 0.9, "child": 0.95}     # v91: deeper (was .93/.96/.95/.97)


def ghost_fx(src, out_wav, kind, af="anull"):
    """A revealed ghost: the SAME natural voice (never robotic), only a little deeper and heavier, with the cold
    echo of an empty room. The formants are kept, so it still sounds like a real person."""
    k = GHOST_DEPTH.get(kind, 0.92)
    if env("GHOST_VOICE") != "soft":             # v91: frightening, but every word still clear
        # main: the same voice, deeper + a cold room; under it a second, much deeper voice (the thing inside her);
        # above it a thin breathy hiss that trembles; before each word a backwards breath
        low = 0.62 if kind == "male" else 0.7
        fc = (f"[0:a]{af},asplit=4[a][b][c][d];"
              f"[a]rubberband=pitch={k:.3f}:formant=preserved,aecho=0.8:0.6:60|140|260:0.3|0.18|0.1,bass=g=4:f=130[m];"
              f"[b]rubberband=pitch={k * low:.3f},lowpass=f=900,volume=0.42,adelay=25[l];"
              f"[c]rubberband=pitch={k:.3f}:formant=preserved,highpass=f=3200,tremolo=f=9:d=0.7,volume=0.22,adelay=45[h];"
              f"[d]areverse,aecho=0.8:0.7:320:0.55,areverse,lowpass=f=5000,volume=0.3[p];"
              "[m][l][h][p]amix=inputs=4:normalize=0,alimiter=limit=0.95,lowpass=f=10000[o]")
        try:
            run(["ffmpeg", "-y", "-i", src, "-filter_complex", fc, "-map", "[o]", "-ac", "1", "-ar", str(SR), out_wav])
            return
        except RuntimeError:
            pass
    g = (f"{af},rubberband=pitch={k:.3f}:formant=preserved,"
         "aecho=0.8:0.55:70|160:0.22|0.12,bass=g=3:f=140,lowpass=f=9000,volume=1.05")
    try:
        run(["ffmpeg", "-y", "-i", src, "-af", g, "-ac", "1", "-ar", str(SR), out_wav])
    except RuntimeError:                       # ffmpeg without rubberband: a plain echo only
        run(["ffmpeg", "-y", "-i", src, "-af", f"{af},aecho=0.8:0.55:70|160:0.22|0.12,bass=g=3:f=140",
             "-ac", "1", "-ar", str(SR), out_wav])


def tts_line(text, voice_spec, gtts_lang, out_wav, emotion="normal"):
    """Speak one line -> mono 44.1k wav, acted with the given emotion. Returns seconds."""
    if MOCK:
        secs = max(1.2, len(text) / 15)
        freq = 180 + (abs(hash(voice_spec[0] + voice_spec[2])) % 200)
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={secs:.2f}",
             "-af", "volume=0.25", "-ar", str(SR), "-ac", "1", out_wav])
        return secs
    voice, rate, pitch, ghost = voice_spec
    er, ep, ev, efx = EMOTION_VOICE.get(str(emotion).lower(), EMOTION_VOICE["normal"])
    rate, pitch = _add(rate, er, "%"), _add(pitch, ep, "Hz")
    volume = f"{ev:+d}%"
    mp3 = out_wav + ".mp3"
    # clean text: symbols/emoji can make the voice service return nothing
    text = re.sub(r"[\u2026]", "...", text)
    text = re.sub(r"[^\w\s\u0900-\u097F\u0980-\u09FF.,!?;:'\"\-()\u0964\u0965]", " ", text)
    text = re.sub(r"\s+", " ", text).strip() or "..."
    ok = False
    # Microsoft's free voice sometimes returns "No audio was received" for some pitch/speed
    # settings (seen with hi-IN-Madhur). So: ask with full settings once; if that fails, ask with
    # plain settings and change pitch/speed ourselves afterwards (sounds the same, never fails).
    def _num(x):
        try:
            return int(str(x).rstrip("%Hz").replace("+", "") or 0)
        except ValueError:
            return 0
    post_pitch, post_tempo = 1.0, 1.0
    tries = [(rate, pitch, volume, False), (rate, "+0Hz", volume, True), ("+0%", "+0Hz", "+0%", True),
             ("+0%", "+0Hz", "+0%", True)]
    if env("ALLOW_MICROSOFT") != "1":
        tries = []                      # Microsoft voices are switched off: straight to the Google backup
    for attempt, (r_, p_, v_, manual) in enumerate(tries):
        try:
            asyncio.run(_edge(text, voice, r_, p_, mp3, v_))
            ok = os.path.exists(mp3) and os.path.getsize(mp3) > 800
            if ok:
                if manual:
                    post_pitch = max(0.9, min(1.15, 1 + _num(pitch) / 200))
                    if r_ == "+0%":
                        post_tempo = max(0.7, min(1.4, 1 + _num(rate) / 100))
                break
        except Exception as e:
            log(f"  voice attempt {attempt + 1} failed ({voice}): {str(e)[:80]}")
            time.sleep(2 + 3 * attempt)
    af = "aresample=44100"
    if ok and (post_pitch != 1.0 or post_tempo != 1.0):
        af = (f"rubberband=pitch={post_pitch:.3f}:tempo={post_tempo:.3f}:formant=preserved,"
              f"aresample=44100")
    if not ok:
        # backup (Google) has only one voice -> change its pitch so characters still differ
        from gtts import gTTS
        gTTS(text, lang=gtts_lang).save(mp3)
        hz = int(pitch.replace("Hz", "")) if pitch.replace("Hz", "").lstrip("+-").isdigit() else 0
        male = voice in LANGS["hi"]["male"] + LANGS["bn"]["male"]
        f = max(0.72, min(1.3, (0.80 if male else 1.0) * (1 + hz / 160)))
        # (the Google voice comes at 24000 Hz: first make it 44100 Hz, THEN change its pitch - without this every
        # line came out ~1.8x too high and too fast, like a cartoon child)
        af = f"aresample=44100,asetrate=44100*{f:.3f},aresample=44100,atempo={min(2.0, max(0.5, 1 / f)):.3f}"
    if efx:
        af += "," + efx
    if ghost:
        ghost_fx(mp3, out_wav, ghost if isinstance(ghost, str) else "male", af)
        return duration(out_wav)
    run(["ffmpeg", "-y", "-i", mp3, "-af", af, "-ac", "1", "-ar", str(SR), out_wav])
    return duration(out_wav)


# ----------------------------------------------------------------- 4. sound engine (no copyright)
def _np():
    import numpy as np
    return np


def _filt(x, kind, freq, order=2):
    from scipy.signal import butter, sosfilt
    sos = butter(order, freq, btype=kind, fs=SR, output="sos")
    return sosfilt(sos, x)


def _env_decay(n, secs):
    np = _np()
    return np.exp(-np.arange(n) / (SR * secs))


def _noise(n, rnd):
    np = _np()
    return rnd.standard_normal(n)


def _brown(n, rnd):
    np = _np()
    b = np.cumsum(rnd.standard_normal(n))
    b = _filt(b, "highpass", 20, 1)
    return b / (np.abs(b).max() + 1e-9)


def _smooth_lfo(n, rnd, speed=0.25):
    """Slowly wandering 0..1 curve."""
    np = _np()
    k = max(4, int(n / SR * speed * 4) + 4)
    pts = rnd.uniform(0, 1, k)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), pts)


def _place(track, sound, at):
    i = int(at * SR)
    if i >= len(track):
        return
    j = min(len(track), i + len(sound))
    track[i:j] += sound[:j - i]


def _user_sfx(tag, n):
    """Use your own file sfx/<tag>.mp3 (or .wav) if you add one."""
    np = _np()
    for ext in ("mp3", "wav", "ogg", "m4a"):
        p = os.path.join(SFX_DIR, f"{tag}.{ext}")
        if os.path.exists(p):
            raw = subprocess.run(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", p, "-t", f"{n / SR:.2f}",
                                  "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True).stdout
            a = np.frombuffer(raw, dtype=np.float32).astype("float64")
            out = np.zeros(n)
            out[:len(a)] = a[:n]
            return out * 0.8
    return None


def synth(tag, n, rnd):
    np = _np()
    user = _user_sfx(tag, n)
    if user is not None:
        return user
    t = np.arange(n) / SR
    out = np.zeros(n)
    if tag == "wind":
        b = _filt(_brown(n, rnd), "bandpass", [150, 900])
        out = b / (np.abs(b).max() + 1e-9) * (0.25 + 0.75 * _smooth_lfo(n, rnd, 0.3)) * 0.55
    elif tag == "rain":
        w = _filt(_noise(n, rnd), "bandpass", [1200, 9000]) * 0.08
        drops = np.zeros(n)
        for _ in range(int(n / SR * 25)):
            k = rnd.integers(0, n)
            drops[k] = rnd.uniform(0.2, 1)
        drops = _filt(drops, "highpass", 2500) * 0.6
        out = (w + drops) * (0.8 + 0.2 * _smooth_lfo(n, rnd))
    elif tag == "thunder":
        for _ in range(max(1, int(n / SR / 12))):
            m = int(SR * rnd.uniform(3, 5))
            th = _filt(_brown(m, rnd), "lowpass", 220) * _env_decay(m, rnd.uniform(0.8, 1.6))
            th[:int(SR * 0.05)] *= np.linspace(0, 1, int(SR * 0.05))
            _place(out, th * 1.4, rnd.uniform(0.3, max(0.4, n / SR - 4)))
    elif tag == "crickets":
        chirp = np.sin(2 * np.pi * 4600 * t[:int(SR * 0.035)]) * np.hanning(int(SR * 0.035))
        x = 0.0
        while x < n / SR:
            for k in range(3):
                _place(out, chirp * 0.07, x + k * 0.06)
            x += rnd.uniform(0.6, 1.1)
    elif tag == "owl":
        def hoot(f, d):
            m = int(SR * d)
            tt = np.arange(m) / SR
            return np.sin(2 * np.pi * (f + 8 * np.sin(2 * np.pi * 6 * tt)) * tt) * np.hanning(m)
        x = rnd.uniform(0.5, 2)
        while x < n / SR - 2:
            _place(out, hoot(380, 0.35) * 0.18, x)
            _place(out, hoot(360, 0.6) * 0.18, x + 0.5)
            x += rnd.uniform(5, 9)
        out = out + _filt(out, "lowpass", 2000) * 0.3
    elif tag == "heartbeat":
        def thump(d):
            m = int(SR * d)
            tt = np.arange(m) / SR
            return np.sin(2 * np.pi * 52 * tt) * _env_decay(m, 0.06)
        x, period = 0.2, 0.95
        while x < n / SR:
            _place(out, thump(0.25) * 0.9, x)
            _place(out, thump(0.25) * 0.6, x + 0.22)
            x += period
            period = max(0.55, period - 0.01)    # speeds up = more tension
    elif tag == "footsteps":
        x = rnd.uniform(0.3, 1)
        while x < n / SR - 0.3:
            m = int(SR * 0.18)
            st = _filt(_noise(m, rnd), "bandpass", [80, 700]) * _env_decay(m, 0.03)
            _place(out, st * 0.6, x)
            x += rnd.uniform(0.55, 0.75)
    elif tag == "creak":
        for _ in range(max(1, int(n / SR / 8))):
            m = int(SR * rnd.uniform(1.2, 2.2))
            tt = np.arange(m) / SR
            f = 170 + 160 * np.sin(np.pi * tt / tt[-1]) + 15 * rnd.standard_normal(m).cumsum() / np.sqrt(m)
            ph = 2 * np.pi * np.cumsum(f) / SR
            saw = (ph / np.pi % 2) - 1
            cr = _filt(saw * (0.5 + 0.5 * (rnd.uniform(0, 1, m) > 0.3)), "bandpass", [300, 2500])
            _place(out, cr * np.hanning(m) * 0.35, rnd.uniform(0.2, max(0.3, n / SR - 2.5)))
    elif tag == "whisper":
        w = _filt(_noise(n, rnd), "bandpass", [1800, 6000])
        syl = (_smooth_lfo(n, rnd, 3.0) > 0.55).astype(float)
        syl = _filt(syl, "lowpass", 12, 1)
        out = w * syl * 0.16 * (0.3 + 0.7 * _smooth_lfo(n, rnd, 0.2))
    elif tag == "clock":
        x = 0.0
        tick = _filt(_noise(int(SR * 0.012), rnd), "highpass", 3000) * np.hanning(int(SR * 0.012))
        while x < n / SR:
            _place(out, tick * 0.35, x)
            x += 1.0
    elif tag == "howl":
        x = rnd.uniform(0.5, 1.5)
        while x < n / SR - 3:
            m = int(SR * 2.6)
            tt = np.arange(m) / SR
            f = 420 + 300 * np.sin(np.pi * tt / tt[-1]) ** 0.7 + 10 * np.sin(2 * np.pi * 5 * tt)
            hw = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.hanning(m)
            hw = hw + 0.5 * np.concatenate([np.zeros(int(SR * 0.25)), hw[:-int(SR * 0.25)]])
            _place(out, hw * 0.12, x)
            x += rnd.uniform(9, 15)
    elif tag == "drip":
        x = rnd.uniform(0.2, 1)
        while x < n / SR:
            m = int(SR * 0.12)
            tt = np.arange(m) / SR
            d = np.sin(2 * np.pi * (1800 - 6000 * tt) * tt) * _env_decay(m, 0.025)
            _place(out, d * 0.3, x)
            x += rnd.uniform(1.2, 3.0)
    elif tag == "knock":
        x = rnd.uniform(0.5, 2)
        for k in range(3):
            m = int(SR * 0.15)
            kn = _filt(_noise(m, rnd), "bandpass", [100, 900]) * _env_decay(m, 0.02)
            _place(out, kn * 1.1, x + k * 0.38)
    elif tag == "scare_hit":
        m = int(SR * 2.5)
        tt = np.arange(m) / SR
        boom = np.sin(2 * np.pi * (60 - 20 * tt) * tt) * _env_decay(m, 0.6)
        stab = _filt(_noise(m, rnd), "bandpass", [2000, 7000]) * _env_decay(m, 0.25) * 0.4
        _place(out, (boom + stab) * 0.9, 0.05)
    return out


SFX_KEYWORDS = [  # words in a sound name -> built-in sound used when no real recording is available
    (("door", "creak", "hinge", "gate", "floorboard", "chair"), "creak"),
    (("knock", "bang on", "tap"), "knock"),
    (("step", "walk", "footstep", "running"), "footsteps"),
    (("thunder", "lightning", "storm"), "thunder"),
    (("rain", "drizzle", "monsoon"), "rain"),
    (("wind", "breeze", "gust"), "wind"),
    (("heart",), "heartbeat"),
    (("clock", "tick"), "clock"),
    (("owl",), "owl"),
    (("howl", "dog", "wolf", "jackal"), "howl"),
    (("drip", "drop", "tap water"), "drip"),
    (("whisper", "murmur", "breath", "giggle", "laugh"), "whisper"),
    (("cricket", "insect", "night", "field"), "crickets"),
    (("scream", "slam", "crash", "shatter", "glass", "hit", "bang", "jump", "sudden", "boom"), "scare_hit"),
]
_SFX_CACHE = {}


def _keyword_tag(name):
    low = str(name).lower()
    for words, tag in SFX_KEYWORDS:
        if any(w in low for w in words):
            return tag
    return None


def _decode(path, max_sec):
    np = _np()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-t", f"{max_sec:.2f}", "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.float32).astype("float64")
    peak = np.abs(a).max() if len(a) else 0
    return a / peak * 0.8 if peak > 0 else a


def freesound(query, loop):
    """Real recorded sound from freesound.org (only Creative-Commons-0 = free for any use)."""
    key = env("FREESOUND_API_KEY")
    if not key or MOCK:
        return None
    ck = (query.lower(), loop)
    if ck in _SFX_CACHE:
        return _SFX_CACHE[ck]
    path = None
    try:
        dur = "[20 TO 600]" if loop else "[0.3 TO 10]"
        words = re.sub(r"[^a-z ]", " ", query.lower()).split()
        stop = {"a", "an", "the", "on", "of", "in", "at", "slowly", "suddenly", "old", "far", "away", "three", "two"}
        core = [w for w in words if w not in stop]
        pairs = [" ".join(core[i:i + 2]) for i in range(len(core) - 1)]
        generic = {"creak": "door creak", "knock": "knocking door", "footsteps": "footsteps wood floor",
                   "thunder": "thunder", "rain": "rain", "wind": "wind howling", "heartbeat": "heartbeat",
                   "clock": "clock ticking", "owl": "owl hoot", "howl": "dog howling night", "drip": "water drip",
                   "whisper": "whisper", "crickets": "crickets night", "scare_hit": "horror impact"}
        g = generic.get(_keyword_tag(query) or "", "")
        # only the exact sound: no single loose words (they bring unrelated sounds), and every recording must
        # really be about this sound (its name / tags contain the important words of what the story says)
        tries = [" ".join(words), " ".join(core)] + pairs + ([g] if g else [])
        adj = {"slow", "fast", "loud", "soft", "quiet", "distant", "heavy", "light", "big", "small", "long", "short",
               "eerie", "creepy", "scary", "dark", "night", "close", "faint", "deep", "low", "high", "sudden"}
        keyw = [w for w in core if len(w) > 2 and w not in adj]

        def stem(w):
            for suf in ("ing", "es", "s", "ed"):
                if w.endswith(suf) and len(w) - len(suf) >= 3:
                    return w[:-len(suf)]
            return w

        def want_of(q):
            return [stem(w) for w in (q.split() if q == g else keyw)]

        def name_hits(x, q):
            nm = str(x.get("name", "")).lower()
            return sum(1 for w in want_of(q) if w in nm)

        def relevant(x, q):
            hay = (str(x.get("name", "")) + " " + " ".join(x.get("tags") or [])).lower()
            want = want_of(q)
            hits = sum(1 for w in want if w in hay)
            # the recording's own NAME must say what it is (tags alone brought 'heavy swallow' for rushing water)
            return name_hits(x, q) >= 1 and hits >= max(1, min(2, len(want)))
        res = []
        for q in dict.fromkeys(t for t in tries if t):
            r = requests.get("https://freesound.org/apiv2/search/", timeout=30, params={
                "query": q, "token": key, "fields": "id,name,tags,duration,previews,avg_rating,num_downloads",
                "filter": f'license:"Creative Commons 0" duration:{dur}', "sort": "score", "page_size": 12})
            res = [x for x in (r.json().get("results", []) if r.ok else []) if relevant(x, q)]
            if res:
                # among the most relevant, prefer well-liked, much-used recordings (better quality)
                res = sorted(res[:6], key=lambda x: (name_hits(x, q), (x.get("avg_rating") or 0) * 10
                                                     + min(x.get("num_downloads") or 0, 5000) / 500), reverse=True)
                break
        if res:
            pick = res[0]
            url = pick["previews"].get("preview-hq-mp3") or pick["previews"].get("preview-lq-mp3")
            path = os.path.join(WORK, f"fs_{pick['id']}.mp3")
            if not os.path.exists(path):
                with open(path, "wb") as f:
                    f.write(requests.get(url, timeout=60).content)
            log(f"    sound: '{query}' -> freesound #{pick['id']} {pick['name'][:40]}")
    except Exception as e:
        log(f"    freesound error for '{query}': {str(e)[:100]}")
        path = None
    _SFX_CACHE[ck] = path
    return path


def get_oneshot(name, rnd, max_sec=4.0):
    """A single sound effect (door creak, scream...). Real recording if possible, else built-in."""
    np = _np()
    p = freesound(name, loop=False)
    if p:
        a = _decode(p, max_sec)
        if len(a) > SR * 0.2:
            fade = min(len(a) // 4, int(SR * 0.3))
            a[-fade:] *= np.linspace(1, 0, fade)
            return a
    tag = _keyword_tag(name)
    if not tag:
        return None
    a = synth(tag, int(SR * max_sec), rnd)
    nz = np.nonzero(np.abs(a) > 0.02)[0]
    if len(nz) == 0:
        return None
    a = a[max(0, nz[0] - int(SR * 0.05)):]
    end = nz[-1] - nz[0] + int(SR * 0.4)
    return a[:max(int(SR * 0.3), end)] / (np.abs(a).max() + 1e-9) * 0.8


LAUGH_WORDS = ("হা হা", "হা-হা", "হাহা", "হি হি", "হি-হি", "হিহি", "খিলখিল", "অট্টহাসি", "হাসি", "হাসল", "হেসে",
               "laugh", "cackle")


def ensure_ghost_laughs(story, want=3):
    """Every story gets the ghost's terrible laugh 2-3 times, even if the story writer forgot to mark it:
    lines where someone laughs, the ghost's first lines, the jump scares."""
    ghosts = [str(c.get("name", "")) for c in story.get("characters", []) if str(c.get("kind", "")).startswith("ghost")]
    if not ghosts:
        return
    lines = [ln for sc in story.get("scenes", []) for ln in sc.get("lines", []) or []]
    have = [ln for ln in lines if ln.get("ghost_laugh")]
    gl = {g.lower(): g for g in ghosts}
    def mark(ln, who):
        if len(have) < want and not ln.get("ghost_laugh"):
            ln["ghost_laugh"] = who
            have.append(ln)
    strong = LAUGH_WORDS[:8] + ("cackle",)            # 'হা হা', 'অট্টহাসি'... anywhere; a plain 'হাসি' only from a ghost
    for ln in lines:                                  # 1) lines that talk about a laugh
        txt, sp = str(ln.get("text", "")), str(ln.get("speaker", "")).lower()
        if any(w in txt for w in strong) or (sp in gl and any(w in txt for w in LAUGH_WORDS)):
            mark(ln, gl.get(sp, ghosts[0]))
    for ln in lines:                                  # 2) the ghost's own first line
        sp = str(ln.get("speaker", "")).lower()
        if sp in gl:
            mark(ln, gl[sp])
            break
    for ln in lines:                                  # 3) the big scares
        if ln.get("jump_scare"):
            mark(ln, ghosts[0])
    for ln in reversed(lines):                        # 4) still too few: the ghost's last words, then the finale
        if len(have) >= 2:
            break
        sp = str(ln.get("speaker", "")).lower()
        if sp in gl:
            mark(ln, gl[sp])
    if len(have) < 2 and len(lines) > 6:
        mark(lines[int(len(lines) * 0.8)], ghosts[0])
    # never two laughs right next to each other
    last = -9
    for k, ln in enumerate(lines):
        if ln.get("ghost_laugh"):
            if k - last < 3:
                ln["ghost_laugh"] = ""
            else:
                last = k
    log(f"  ghost laughs in this story: {sum(1 for ln in lines if ln.get('ghost_laugh'))}")


GHOST_LAUGH_QUERIES = {
    "female": ["evil woman laugh", "female evil laugh", "witch laugh", "creepy woman laugh"],
    "old_female": ["witch cackle", "old woman cackle", "evil witch laugh", "evil woman laugh"],
    "male": ["evil laugh male", "demonic laugh", "deep evil laugh", "monster laugh"],
    "child": ["creepy child laugh", "evil child laugh", "child giggle creepy", "creepy girl laugh"],
}


def mark_reveals(story):
    """When do the listeners learn that a character is a ghost? Before that its voice is a plain human voice;
    from then on the same voice, a little deeper, with a cold echo. From the story's "ghost_reveal" (scene number),
    else the ghost's first laugh / jump scare, else its first line."""
    ghosts = [str(c.get("name", "")) for c in story.get("characters", []) if str(c.get("kind", "")).startswith("ghost")]
    given = story.get("ghost_reveal") if isinstance(story.get("ghost_reveal"), dict) else {}
    given = {ascii_text(k).lower(): v for k, v in given.items()}
    scenes = story.get("scenes", [])
    for gname in ghosts:
        key = ascii_text(gname).lower()
        rev = None
        try:
            rev = max(0, int(str(given.get(key, "")).strip()[:2]) - 1)
        except ValueError:
            pass
        if rev is None:
            for i, s in enumerate(scenes):
                if any(ascii_text(str(ln.get("ghost_laugh", ""))).lower() == key or
                       (ln.get("jump_scare") and key in ascii_text(str(ln.get("speaker", ""))).lower())
                       for ln in s.get("lines") or []):
                    rev = i
                    break
        if rev is None:
            rev = 0
        for i, s in enumerate(scenes):
            for ln in s.get("lines") or []:
                if ascii_text(str(ln.get("speaker", ""))).lower() == key:
                    ln["_revealed"] = i >= rev
        log(f"  {gname}: a normal voice until scene {rev + 1}, then the ghost's voice")


def ghost_of(voices, name, speaker):
    """Which kind of ghost laughs (female / old_female / male / child): the named ghost, else the speaker,
    else the story's first ghost."""
    for n in (name, speaker):
        spec = voices.map.get(str(n or "").lower())
        if spec and spec[3]:
            return spec[3]
    return next((v[3] for v in voices.map.values() if v[3]), "female")


def ghost_laugh_sound(kind, rnd, max_sec=4.5):
    """A harsh, piercing ghost laugh for this kind of ghost: a real recording, pitched for the ghost
    (deeper for a man, shriller for a woman/child), with a cold double voice and echoes."""
    np = _np()
    kind = kind if kind in GHOST_LAUGH_QUERIES else "female"
    for q in GHOST_LAUGH_QUERIES[kind]:
        p = freesound(q, loop=False)
        if not p:
            continue
        a = _decode(p, max_sec)
        if len(a) < SR * 0.5:
            continue
        def shift(x, f):                              # f < 1 deeper/slower, f > 1 higher
            idx = np.arange(0, len(x) - 1, f)
            return np.interp(idx, np.arange(len(x)), x).astype(np.float32)
        main_f, layer_f = {"male": (0.86, 0.72), "old_female": (0.97, 1.18),
                           "child": (1.06, 1.25), "female": (1.03, 1.22)}[kind]
        a = shift(a, main_f)
        b = shift(a, layer_f / main_f)
        n = max(len(a), len(b))
        out = np.zeros(n + int(SR * 0.9), np.float32)
        out[:len(a)] += a
        out[:len(b)] += b * 0.35                      # a second, inhuman voice inside the laugh
        for d, g in ((0.11, 0.45), (0.26, 0.3), (0.47, 0.18)):   # cold stone-room echoes
            k = int(SR * d)
            out[k:k + len(a)] += a * g
        fade = min(len(out) // 4, int(SR * 0.4))
        out[-fade:] *= np.linspace(1, 0, fade)
        return out / (np.abs(out).max() + 1e-9) * 0.95
    log(f"    no ghost laugh found ({kind})")
    return None


PLACE_SOUNDS = [   # (words that show where we are, the real background sound of such a place at night)
    (("cremation", "burning ghat", "shoshan", "শ্মশান", "chita"), "river at night with crackling funeral pyre fire"),
    (("ghat", "river", "boat", "ferry", "ঘাট", "নদী"), "river water lapping at a ghat at night"),
    (("rain", "storm", "monsoon", "বৃষ্টি", "ঝড়"), "heavy rain on a tin roof at night"),
    (("railway", "station", "platform", "train", "স্টেশন"), "empty railway platform at night with distant train"),
    (("hospital", "ward", "হাসপাতাল"), "quiet hospital corridor at night with distant beeping"),
    (("metro", "underground"), "empty metro station hum"),
    (("hill", "fog", "pine", "kurseong", "darjeeling", "পাহাড়", "কুয়াশা"), "cold wind in pine trees on a foggy hill"),
    (("forest", "jungle", "জঙ্গল", "বন"), "night forest insects and a distant owl"),
    (("pond", "paddy", "field", "village", "bamboo", "পুকুর", "গ্রাম", "ধানখেত"), "crickets and frogs at a village pond at night"),
    (("hostel", "flat", "apartment", "kolkata", "city", "street", "office", "lane", "শহর", "কলকাতা"),
     "distant city traffic at night with a dog barking far away"),
    (("rajbari", "zamindar", "palace", "mansion", "old house", "haveli", "জমিদার", "রাজবাড়ি"),
     "old empty mansion at night with a clock ticking and wind in the corridors"),
    (("temple", "মন্দির"), "quiet temple courtyard at night with a soft wind"),
]


def authentic_ambience(place, wanted, lines=None):
    """The background must be the REAL sound of this very place: the writer's choice is kept only when it fits the
    place; otherwise (or when missing) the real sound of such a place is used. Never a sound from elsewhere."""
    where = " ".join([str(place or "")] + [str(x.get("en", "")) for x in (lines or [])[:3]]).lower()
    real = [snd for words, snd in PLACE_SOUNDS if any(w in where for w in words)]
    keep = []
    for w in wanted or []:
        wl = str(w).lower()
        if not real or any(set(re.findall(r"[a-z]{4,}", wl)) & set(re.findall(r"[a-z]{4,}", r_)) for r_ in real):
            keep.append(str(w))
    if re.search(r"\b(morning|daytime|day|noon|afternoon|sunlight|sunny|dawn)\b|সকাল|দুপুর", where) and \
            not re.search(r"\b(night|midnight|dark|evening|dusk)\b|রাত|সন্ধ্যা", where):   # a daytime scene
        day = {"crickets and frogs at a village pond at night": "birds, a distant cow and village life in the day",
               "night forest insects and a distant owl": "forest birds and rustling leaves in the day",
               "distant city traffic at night with a dog barking far away": "city traffic and street sounds in the day"}
        real = [day.get(r_, r_.replace(" at night", "")) for r_ in real]
    out = keep[:1] + [r_ for r_ in real if r_ not in keep]
    return out or list(wanted or [])


def get_ambience(name, n, rnd):
    """A background sound for the whole scene (rain, crickets...), looped to n samples."""
    np = _np()
    p = freesound(name, loop=True)
    if p:
        a = _decode(p, 120)
        if len(a) > SR * 3:
            reps = int(np.ceil(n / len(a))) + 1
            a = np.tile(a, reps)[:n]
            fade = min(n // 6, int(SR * 1.5))
            a[:fade] *= np.linspace(0, 1, fade)
            a[-fade:] *= np.linspace(1, 0, fade)
            return a * 0.6
    tag = _keyword_tag(name)
    if tag and tag != "scare_hit":
        return synth(tag, n, rnd)
    return None


MOOD_MUSIC = {"creepy": "dark ambient horror music loop", "tense": "suspense tension music loop",
              "scare": "horror suspense music", "sad": "sad dark piano ambient", "calm": "calm dark ambient pad music"}


def mood_music(mood, n, rnd):
    """Background score for the scene's mood: a real CC0 recording from freesound (the same one for every scene of
    that mood in a video, like a show's own score). None if none is found - the synthetic drone stays."""
    if env("MOOD_MUSIC") == "0":
        return None
    q = MOOD_MUSIC.get(str(mood).lower(), MOOD_MUSIC["creepy"])
    try:
        p = freesound(q, loop=True)                   # only a real recording - never a synthetic stand-in
        if not p:
            return None
        np = _np()
        a = _decode(p, 120)
        if len(a) < SR * 5:
            return None
        a = np.tile(a, int(np.ceil(n / len(a))) + 1)[:n]
        fade = min(n // 6, int(SR * 1.5))
        a[:fade] *= np.linspace(0, 1, fade)
        a[-fade:] *= np.linspace(1, 0, fade)
        return a * 0.5
    except Exception:
        return None


def drone(n, rnd, mood):
    """Background horror music bed made from slow detuned tones."""
    np = _np()
    t = np.arange(n) / SR
    base = rnd.choice([49.0, 55.0, 58.27, 61.74])
    level = {"calm": 0.07, "sad": 0.08, "creepy": 0.10, "tense": 0.12, "scare": 0.14}.get(mood, 0.09)
    out = np.zeros(n)
    for mult, amp in ((1, 1.0), (1.5, 0.45), (2.02, 0.35), (2.38, 0.18 if mood in ("tense", "scare") else 0.0)):
        f = base * mult * (1 + 0.003 * np.sin(2 * np.pi * rnd.uniform(0.05, 0.15) * t))
        out += amp * np.sin(2 * np.pi * np.cumsum(f) / SR)
    air = _filt(_noise(n, rnd), "bandpass", [300, 1400]) * 0.12
    out = (out / 2.0 + air) * (0.6 + 0.4 * _smooth_lfo(n, rnd, 0.15))
    fade = min(n // 4, int(SR * 1.5))
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out * level


def read_wav(path):
    np = _np()
    with wave.open(path) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype("float64") / 32768
    return a


def write_wav(path, a):
    np = _np()
    a = np.clip(a, -1, 1)
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())


SCENE_FX = {}          # scene index -> {"jump": [seconds], "flash": [seconds]} for the camera effects


def word_time(a, text, word):
    """When (seconds into the spoken line) is this word said? The words are spread over the time the voice
    is really sounding (pauses skipped), so a knock lands exactly on 'knock', not before or after the line."""
    np = _np()
    w = str(word or "").strip(" .,!?।\"'")
    if not w:
        return None
    k = text.find(w)
    if k < 0:                                     # small spelling differences: try the first part of the word
        k = text.find(w[:max(2, len(w) * 2 // 3)])
    if k < 0:
        return None
    frac = k / max(1, len(text))
    hop = int(SR * 0.02)
    m = len(a) // hop
    if m < 3:
        return frac * len(a) / SR
    rms = np.sqrt(np.mean(a[:m * hop].reshape(m, hop) ** 2, axis=1))
    voiced = rms > max(0.02, 0.12 * np.percentile(rms, 95))
    cum = np.cumsum(voiced)
    if cum[-1] == 0:
        return frac * len(a) / SR
    i = int(np.searchsorted(cum, frac * cum[-1]))
    return min(i, m - 1) * hop / SR


SHOW_STING = True
STORY_PART = [1]             # where the story itself starts in the video (after the hook and the title)
STING_AT = [0]               # which part of the video gets the opening sound (the title, after the cold open)
HOOK_TEXT = [""]             # big words on screen in the first seconds (the thumbnail's hook)


def signature_sting():
    """The show's sound signature (always identical): a cold breath, two slow heartbeats, a deep hit."""
    np = _np()
    r = np.random.default_rng(4242)
    n = int(SR * 3.2)
    out = np.zeros(n)
    w = synth("whisper", int(SR * 1.6), r) * np.linspace(0, 1, int(SR * 1.6)) ** 2 * 0.6
    out[:len(w)] += w
    hb = synth("heartbeat", int(SR * 1.2), r) * 0.8
    out[int(SR * 0.9):int(SR * 0.9) + len(hb)] += hb[:n - int(SR * 0.9)]
    hit = synth("scare_hit", int(SR * 1.2), r)
    s = int(SR * 2.0)
    out[s:s + len(hit)] += hit[:n - s]
    return out / (np.abs(out).max() + 1e-9) * 0.85


MOOD_SEED = [0]            # set per story (from its title) - each story its own little score


def mood_bed(seconds, mood="creepy", seed=0):
    """v115: our OWN opening music for the story (no one else's music - nothing to claim): a slow dark drone in a key
    chosen by the story, a swelling pad and two or three distant bell tones; a sad story gets a softer, lower key"""
    np = _np()
    r = np.random.default_rng(9000 + int(seed))
    n = int(SR * seconds)
    tt = np.arange(n) / SR
    base = {"sad": 98.0, "calm": 110.0, "tense": 82.4, "scare": 77.8}.get(mood, 87.3) * (2 ** (r.integers(-2, 3) / 12))
    drone = (np.sin(2 * np.pi * base * tt) + 0.6 * np.sin(2 * np.pi * base * 1.0059 * tt)
             + 0.35 * np.sin(2 * np.pi * base * 1.5 * tt + 0.7) + 0.2 * np.sin(2 * np.pi * base * (1.189 if mood == "sad" else 1.06) * tt))
    swell = np.clip(tt / max(1.0, seconds * 0.45), 0, 1) ** 1.6 * np.clip((seconds - tt) / 1.5, 0, 1)
    out = drone * swell * 0.35
    for k in range(int(r.integers(2, 4))):
        st = int(SR * r.uniform(0.6, max(0.8, seconds - 2.0)))
        f = base * r.choice([4, 6, 8]) * (2 ** (r.integers(0, 5) / 12))
        m = min(n - st, int(SR * 2.5))
        tb = np.arange(m) / SR
        out[st:st + m] += np.sin(2 * np.pi * f * tb) * np.exp(-tb * 1.8) * 0.18
    return out / (np.abs(out).max() + 1e-9) * 0.6


def make_scene_audio(lines, voices, lang, idx, sounds, mood, out_wav, ambience=None, place=""):
    """Like a radio drama: every line is spoken with its own voice + emotion, and each sound
    effect is placed exactly where the story says it happens (before / during / after the line).
    Ambience (rain, crickets...) and music run underneath and get quieter while people talk.
    Returns (seconds, [(start, dur, speaker_is_narrator, text)])."""
    np = _np()
    rnd = np.random.default_rng(1000 + idx)
    gap, lead, tail = 0.38, 0.5, 1.15
    if _VSP and env("VOICE_STYLE") != "0":           # the reference presenter's own pause between sentences
        gap = float(_VSP.get("pauses_for_the_sound_track", {}).get("between_lines_s", gap))
    pieces, subs, cues, silences, t = [], [], [], [], lead
    if idx == STING_AT[0] and env("MOOD_BED") != "0" and VOICE_CONTEXT[0] == "main":
        cues.append((0.0, mood_bed(9.0, mood, MOOD_SEED[0]), 0.32, "mood_bed"))   # v115: the story's own score
    if idx == STING_AT[0] and SHOW_STING:             # our show's own opening sound - the same every day
        cues.append((0.05, signature_sting(), 0.7, "sting"))
        t += 0.9                                      # the voice comes in over the sound (no silent gap)
    for j, ln in enumerate(lines):
        text = str(ln.get("text", "")).strip()
        if not text:
            continue
        sfx = [x for x in (ln.get("sfx") or []) if isinstance(x, dict) and x.get("sound")]
        # a sound tied to a word of the line plays exactly on that word (in sync with the voice)
        on_word = [x for x in sfx if str(x.get("word", "")).strip() and str(x["word"]).strip(" .,!?।") in text]
        sfx = [x for x in sfx if x not in on_word]
        before = [x for x in sfx if str(x.get("when", "")).startswith("before")]
        during = [x for x in sfx if str(x.get("when", "")).startswith("during")]
        after = [x for x in sfx if str(x.get("when", "")).startswith("after")]
        # sounds that happen first, e.g. "the door creaked..." -> creak, then the words
        for x in before[:3]:
            snd = get_oneshot(x["sound"], rnd)
            if snd is not None:
                cues.append((t, snd, 0.85, x["sound"]))
                t += min(len(snd) / SR, 2.2) * 0.75 + 0.15
        if ln.get("ghost_laugh"):
            # the ghost's harsh, piercing laugh (a real recording, made bigger and colder), then the words
            lg = ghost_laugh_sound(ghost_of(voices, ln.get("ghost_laugh"), ln.get("speaker")), rnd)
            if lg is not None:
                cues.append((t, lg, 1.0, "ghost_laugh"))
                t += min(len(lg) / SR, 4.0) * 0.8 + 0.1
                log("    ghost laugh added")
        if ln.get("jump_scare"):
            # a real jump scare: a long, held silence (only a slow heartbeat) ... then the sudden hit
            t += 1.4
            silences.append((max(0.0, t - 2.4), t))
            cues.append((t - 1.35, synth("heartbeat", int(SR * 1.3), rnd) * 0.45, 0.8, "heartbeat"))
            cues.append((t, synth("scare_hit", int(SR * 2.5), rnd), 1.0, "scare_hit"))
            t += 0.45
        if ln.get("pre_audio") and os.path.exists(str(ln["pre_audio"])):
            try:                                      # v112: YOUR own voice (from Telegram) before this line
                ov = read_wav(ln["pre_audio"])
                cues.append((t, ov, 1.0, "owner_voice"))
                t += len(ov) / SR + 0.4
            except Exception as e:
                log("    your voice clip skipped:", str(e)[:80])
        spec = voices.for_speaker(ln.get("speaker", "narrator"))
        if spec[3] and not ln.get("_revealed", True):  # the ghost is not known yet: a plain human voice
            spec = (spec[0], spec[1], spec[2], False)
        p = os.path.join(WORK, f"v_{idx:02d}_{j:02d}.wav")
        from_gemini = True
        if (idx, j) in GEMINI_CACHE:
            shutil.copy(GEMINI_CACHE[(idx, j)], p)
        elif not gemini_line(extras.performed(ln), gemini_persona(voices, ln.get("speaker", "narrator"),
                                                                 ln.get("_revealed", True)),
                             ln.get("emotion", "normal"), lang, p, str(ln.get("delivery", ""))):
            from_gemini = False
            tts_line(extras.strip_tags(text), spec, LANGS[lang]["gtts"], p, ln.get("emotion", "normal"))
        if from_gemini and spec[3]:
            raw_g = p.replace(".wav", "_g.wav")
            shutil.move(p, raw_g)
            ghost_fx(raw_g, p, spec[3] if isinstance(spec[3], str) else "male")
        if NARR_TEMPO[0] != 1.0 and VOICE_CONTEXT[0] == "main" and \
                str(ln.get("speaker", "narrator")).lower().startswith("narrat"):
            try:                                      # the reference presenter's pace (pitch unchanged)
                tp_ = p.replace(".wav", "_tempo.wav")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-af", f"atempo={NARR_TEMPO[0]:.3f}",
                                "-ar", str(SR), "-ac", "1", tp_], check=True)
                os.replace(tp_, p)
            except Exception as e_:
                log("    narrator speed not changed:", str(e_)[:80])
        a = read_wav(p)
        try:                                          # Strict repeat guard: NEVER cut mid-sentence!
            from tvtoon import voicecheck as _VC
            plain_clean = extras.strip_tags(text)
            exp_sec = _VC.expected_seconds(plain_clean)
            cur_sec = len(a) / float(SR)
            # Only invoke acoustic repeat-cutting if audio is unmistakably bloated (> 1.75x expected and > 4.2s)
            if cur_sec > max(4.2, exp_sec * 1.75):
                a_trim, rep_ = _VC.fix_repeats(a, SR, plain_clean)
                trim_sec = len(a_trim) / float(SR)
                if rep_ and "said again" in rep_ and trim_sec >= max(1.0, exp_sec * 0.92):
                    pad = np.zeros(int(SR * 0.16), dtype=a_trim.dtype)
                    a = np.concatenate([a_trim, pad])
                    write_wav(p, a)
                    log(f"    the voice repeated itself in scene {idx + 1} line {j + 1} ({rep_}) - the repeat was cut cleanly")
                elif rep_ and "said again" in rep_:
                    log(f"    kept full line in scene {idx + 1} line {j + 1} (prevented mid-line cut: {trim_sec:.1f}s < {exp_sec:.1f}s)")
            # Ensure every line ends with a small clean silence cushion so the final syllable never clips
            tail_chk = a[-int(SR * 0.08):] if len(a) > int(SR * 0.08) else a
            if len(tail_chk) and float(np.abs(tail_chk).max()) > 0.01:
                a = np.concatenate([a, np.zeros(int(SR * 0.10), dtype=a.dtype)])
        except Exception as e_:
            log("    repeat check skipped:", str(e_)[:80])
        pk = np.abs(a).max()
        if pk > 0:                                    # every voice equally clear; whispers softer
            emo = str(ln.get("emotion", "normal")).lower()
            a = a / pk * {"whisper": 0.6, "shout": 0.97, "angry": 0.93}.get(emo, 0.88)
        if spec[3]:                                   # the revealed ghost: a cold swell just before it speaks
            m = int(SR * 1.2)
            swell = _filt(_noise(m, rnd), "bandpass", [300, 3000]) * np.linspace(0, 1, m) ** 2 * 0.25
            cues.append((max(0.0, t - 1.1), swell, 1.0, "ghost_swell"))
        pieces.append((t, a, bool(spec[3])))
        sp = ascii_text(ln.get("speaker", "")).lower()
        is_nar = (not sp) or sp.startswith("narrat") or voices.cast.find(sp) is None
        subs.append((t, len(a) / SR, is_nar, text))
        if is_nar and VOICE_CONTEXT[0] == "main":
            NARR_WAVS.append(p)
        if not is_nar:                               # the speaker's name shown in the subtitles
            c_ = voices.cast.find(sp)
            SUB_NAME[text] = NAME_LOCAL.get(c_["name"].lower(), c_["name"]) if c_ else ""
        extras.remember_voice(text, a, SR)
        for x in on_word[:3]:
            wt = word_time(a, text, x.get("word"))
            snd = get_oneshot(x["sound"], rnd, max_sec=6.0)
            if snd is not None and wt is not None:
                cues.append((t + max(0.0, wt - 0.05), snd, 0.75, x["sound"]))
        for x in during[:3]:
            snd = get_oneshot(x["sound"], rnd, max_sec=min(6.0, len(a) / SR + 1))
            if snd is not None:
                cues.append((t + 0.25, snd, 0.55, x["sound"]))
        t += len(a) / SR + gap
        for x in after[:3]:
            snd = get_oneshot(x["sound"], rnd)
            if snd is not None:
                cues.append((t - gap + 0.1, snd, 0.85, x["sound"]))
                t += min(len(snd) / SR, 2.0) * 0.7
    total = t - gap + tail
    total = math.ceil(total * FPS - 1e-6) / FPS   # a whole number of video frames: picture and sound never drift
    n = int(total * SR)

    # voices: people in the middle; a ghost's voice drifts around the listener's head
    vL, vR = np.zeros(n), np.zeros(n)
    for start, a, is_ghost in pieces:
        if is_ghost and SPATIAL and STATE.get("binaural"):   # v96: the headphone episode - the ghost circles you
            side = 1 if rnd.uniform() < 0.5 else -1
            l, r = extras.spatialize(a, side * 120, -side * 120, SR)
            l, r = extras.reverb_stereo(l, r, "room", SR, seed=idx + 7)
        elif is_ghost and SPATIAL:                    # in front of us, clear - only the cold room around it
            l, r = extras.reverb_stereo(a, a, "room", SR, seed=idx + 7)
        else:
            l, r = a, a
        _place(vL, l, start)
        _place(vR, r, start)

    # background: music + place ambience (from the story) + any old-style tags
    bed = drone(n, rnd, mood)
    music = mood_music(mood, n, rnd)                  # a real (free CC0) score under the scene, by its mood
    if music is not None:
        bed = bed * 0.55 + music * 0.45
    for name in authentic_ambience(place, ambience, lines)[:1]:      # ONE place sound, not a pile of them
        amb = get_ambience(str(name), n, rnd)
        if amb is not None:
            bed += amb * 0.5
    for tag in (sounds or [])[:1]:
        if tag in SOUND_TAGS and tag != "scare_hit":
            bed += synth(tag, n, rnd) * 0.35

    # sound effects come from a direction (3D for headphones), with the echo of the place
    fxL, fxR = np.zeros(n), np.zeros(n)
    fxinfo = {"jump": [], "flash": []}
    for start, snd, vol, name in cues:
        low = str(name).lower()
        if low == "scare_hit":
            fxinfo["jump"].append(start)
        if any(k in low for k in ("thunder", "lightning", "storm")):
            fxinfo["flash"].append(start + 0.05)
        a0, a1, _ = extras.spatial_path(name, rnd) if SPATIAL else (0, 0, 0)
        l, r = extras.spatialize(snd * vol, a0, a1, SR)
        _place(fxL, l, start)
        _place(fxR, r, start)
    SCENE_FX[idx] = fxinfo
    if SPATIAL:
        fxL, fxR = extras.reverb_stereo(fxL, fxR, extras.room_kind(f"{place} {' '.join(ambience or [])}"), SR, seed=idx)
    bedL, bedR = extras.widen(bed, SR) if SPATIAL else (bed, bed)

    # quieter background while someone talks; near silence before a jump scare
    talk = np.zeros(n)
    for start, a, _g in pieces:
        talk[int(start * SR):int(start * SR) + len(a)] = 1
    talk = np.clip(_filt(talk, "lowpass", 4, 1) * 1.15, 0, 1)    # starts a moment before, ends a moment after
    quiet = np.ones(n)
    for s0, s1 in silences:
        quiet[int(s0 * SR):int(s1 * SR)] = 0.08
    quiet = _filt(quiet, "lowpass", 6, 1)
    # between the lines the place's sound is BIG (rain, wind, the house creaking); while someone speaks it
    # drops well down so every word is clear, and it swells back up as soon as the words end
    # the background is set by the VOICE's loudness (never by chance): while someone speaks it is far below the
    # words (about -24 dB), between the lines it comes up softly, and only the first seconds of a scene let the
    # place be heard clearly (where are we?) - so the conversation is always clear
    vmask = talk > 0.5
    v_rms = float(np.sqrt(np.mean(vL[vmask] ** 2))) if vmask.any() else 0.1
    b_rms = float(np.sqrt(np.mean(np.concatenate([bedL, bedR]) ** 2))) or 1.0
    level = float(env("BG_LEVEL") or 0.30) * v_rms / b_rms
    bedL, bedR = bedL * level, bedR * level
    opening = np.ones(n)
    k0 = min(n, int(SR * 3.0))
    opening[:k0] = np.linspace(1.8, 1.0, k0)
    duck = (1.0 - 0.8 * talk) * quiet * opening
    mixL = vL * 0.95 + bedL * duck + fxL * (1 - 0.45 * talk)
    mixR = vR * 0.95 + bedR * duck + fxR * (1 - 0.45 * talk)
    peak = max(np.abs(mixL).max(), np.abs(mixR).max())
    if peak > 0.98:
        mixL, mixR = mixL * 0.98 / peak, mixR * 0.98 / peak
    extras.write_stereo_wav(out_wav, mixL, mixR, SR)
    return total, subs


# ----------------------------------------------------------------- fonts
def find_font(lang):
    g = LANGS[lang]["font_glob"]
    cands = [env(f"FONT_PATH_{lang.upper()}")]
    cands += glob.glob(f"/usr/share/fonts/**/{g}-Bold.ttf", recursive=True)
    cands += glob.glob(os.path.join(HERE, "fonts", f"{g}*.ttf"))
    cands += glob.glob(f"/usr/share/fonts/**/{g}*.tt*", recursive=True)
    for c in cands:
        if c and os.path.exists(c):
            return c
    sys.exit(f"ERROR: font for {lang} not found (install fonts-noto-core).")


FONT = None


def font(size):
    from PIL import features                 # Bengali/Hindi shaping needs Raqm; without it, still never crash
    eng = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
    return ImageFont.truetype(FONT, size, layout_engine=eng)


# ----------------------------------------------------------------- 5. thumbnail
def make_thumbnail(base_img, text, out, label):
    """Viral YouTube-style thumbnail: punchy, high-contrast picture with the scary face on the
    right, huge 2-line text on the left (white + red banner), glow, red frame and a label tag."""
    from PIL import ImageEnhance
    img = Image.open(base_img).convert("RGB").resize((W, H))
    img = ImageEnhance.Contrast(img).enhance(1.3)
    img = ImageEnhance.Color(img).enhance(1.25)
    img = ImageEnhance.Sharpness(img).enhance(1.8)
    img = ImageEnhance.Brightness(img).enhance(1.08)
    # dark fade on the left half so the text pops
    shade = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(shade)
    for x in range(int(W * 0.62)):
        d.line([(x, 0), (x, H)], fill=int(215 * (1 - x / (W * 0.62)) ** 1.3))
    for y in range(int(H * 0.7), H):                                   # and a bit at the bottom
        d.line([(0, y), (W, y)], fill=max(0, min(255, int(160 * (y - H * 0.7) / (H * 0.3)))))
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, shade)

    words = text.strip().split()
    if len(words) >= 2:
        half = len(words) // 2 + len(words) % 2
        lines = [" ".join(words[:half]), " ".join(words[half:])]
    else:
        lines = [text.strip()]
    box_w = int(W * 0.62)
    probe = ImageDraw.Draw(img)
    size = 170
    while size > 56:
        f = font(size)
        if all(probe.textlength(l, font=f) <= box_w - 70 for l in lines) and size * 1.35 * len(lines) <= H * 0.7:
            break
        size -= 6
    f = font(size)
    lh = int(size * 1.38)
    y0 = int((H - lh * len(lines)) / 2) + 10
    x0 = 46

    # red glow behind the text
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for i, l in enumerate(lines):
        gd.text((x0, y0 + i * lh), l, font=f, fill=(255, 0, 0, 255), stroke_width=size // 6, stroke_fill=(255, 0, 0, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")

    draw = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        y = y0 + i * lh
        if i == len(lines) - 1 and len(lines) > 1:                    # last line on a red banner
            tw = draw.textlength(l, font=f)
            draw.rounded_rectangle([x0 - 18, y - size * 0.02, x0 + tw + 18, y + size * 1.22], radius=18,
                                   fill=(210, 0, 0))
            draw.text((x0, y), l, font=f, fill=(255, 255, 255), stroke_width=max(4, size // 22), stroke_fill=(70, 0, 0))
        else:
            draw.text((x0, y), l, font=f, fill=(255, 238, 0), stroke_width=max(6, size // 12), stroke_fill=(0, 0, 0))

    # label tag + red frame
    lf = font(40)
    tw = draw.textlength(label, font=lf)
    draw.rounded_rectangle([30, 26, 30 + tw + 44, 26 + 72], radius=14, fill=(0, 0, 0), outline=(255, 30, 30), width=4)
    draw.text((52, 30), label, font=lf, fill=(255, 255, 255))
    draw.rectangle([0, 0, W - 1, H - 1], outline=(220, 0, 0), width=12)
    img.save(out, quality=94)


# ----------------------------------------------------------------- 6. video
_REMBG = None
_LOOK = {}


_REMBG_LOCK = None


def cutout_session():
    global _REMBG, _REMBG_LOCK
    if _REMBG is not None:
        return _REMBG
    import threading
    if _REMBG_LOCK is None:
        _REMBG_LOCK = threading.Lock()
    with _REMBG_LOCK:
        if _REMBG is None:
            from rembg import new_session
            try:
                _REMBG = new_session("isnet-general-use")
            except Exception as e:
                log("  cut-out model unavailable, using small model:", str(e)[:120])
                _REMBG = new_session("u2netp")
    return _REMBG


def split_layers(img_path):
    np = _np()
    import cv2
    from rembg import remove
    pic = Image.open(img_path).convert("RGB").resize((W, H))
    alpha = np.array(remove(pic, session=cutout_session(), only_mask=True).convert("L").resize((W, H)))
    part = (alpha > 128).mean()
    if part < 0.03 or part > 0.60:
        return None
    rgb = np.array(pic)
    hole = cv2.dilate((alpha > 40).astype("uint8") * 255, np.ones((25, 25), "uint8"))
    small = cv2.inpaint(cv2.resize(rgb, (W // 2, H // 2)), cv2.resize(hole, (W // 2, H // 2)), 9,
                        cv2.INPAINT_TELEA)
    bg = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)
    bg = np.where(hole[..., None] > 0, cv2.GaussianBlur(bg, (0, 0), 3), rgb)
    return bg, np.dstack([rgb, cv2.GaussianBlur(alpha, (0, 0), 1.2)])


def horror_look():
    """Pre-made vignette, film grain and fog textures (made once, reused every frame)."""
    if _LOOK:
        return _LOOK
    np = _np()
    import cv2
    rnd = np.random.default_rng(7)
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    _LOOK["vignette"] = np.clip(1.15 - 0.55 * r ** 1.6, 0.25, 1)[..., None].astype("float32")
    _LOOK["grain"] = [cv2.GaussianBlur((rnd.standard_normal((H, W)) * 4.5).astype("float32"), (0, 0), 0.8)[..., None]
                      for _ in range(6)]   # soft grain: looks like film, keeps the file small
    fog = cv2.resize(rnd.uniform(0, 1, (12, 24)).astype("float32"), (W * 2, H), interpolation=cv2.INTER_CUBIC)
    fog = cv2.GaussianBlur(fog, (0, 0), 25)
    _LOOK["fog"] = np.clip((fog - fog.min()) / (fog.max() - fog.min() + 1e-6), 0, 1)
    return _LOOK


def grade(frame_f32, f, sec, mood, rnd_flicker):
    """Cold colors, vignette, drifting fog, grain and a little light flicker."""
    np = _np()
    look = horror_look()
    gray = frame_f32.mean(axis=2, keepdims=True)
    frame = frame_f32 * 0.78 + gray * 0.22                       # slightly desaturated
    frame *= np.array([1.06, 0.98, 0.90], "float32")             # BGR: cooler
    off = int((sec * 18) % W)
    fog = look["fog"][:, off:off + W]
    if fog.shape[1] < W:
        fog = np.concatenate([fog, look["fog"][:, :W - fog.shape[1]]], axis=1)
    frame = frame + fog[..., None] * np.array([38, 36, 32], "float32")
    frame *= look["vignette"]
    flick = 1.0
    if mood in ("creepy", "tense", "scare"):
        flick = 1 - 0.10 * rnd_flicker[f % len(rnd_flicker)]
    frame = frame * flick + look["grain"][f % 6]
    return frame


_LAYER_CACHE = {}


def _layers_for(img):
    """Background + cut-out foreground for one picture (cached, pictures repeat)."""
    np = _np()
    import cv2
    if img in _LAYER_CACHE:
        return _LAYER_CACHE[img]
    layers = None
    try:
        layers = split_layers(img)
    except Exception as e:
        log(f"  cut-out failed: {str(e)[:100]}")
    d = {}
    if layers is not None:
        bg, fg = layers
        d["fg_a"] = fg[..., 3].astype("float32") / 255.0
        d["fg"] = cv2.cvtColor(fg[..., :3], cv2.COLOR_RGB2BGR).astype("float32")
        d["fg_rgb"] = fg[..., :3].astype("float32")
        d["faces"] = []
        if env("FACE_ANIM") == "1":                   # face animation is OFF for horror (turn on with FACE_ANIM=1)
            try:                                      # eyes + mouth for blinking, looking around and talking
                import animate
                d["faces"] = sorted(animate.find_faces(np.ascontiguousarray(fg[..., :3])),
                                    key=lambda f_: -f_["mouth"][2])
            except Exception as e:
                log(f"  face animation skipped: {str(e)[:100]}")
        ys, xs = np.nonzero(d["fg_a"] > 0.5)
        d["cx"], d["cy"] = float(xs.mean()), float(ys.max())
        d["head"] = float(ys.min() + 0.28 * (ys.max() - ys.min()))
    else:
        bg = np.array(Image.open(img).convert("RGB").resize((W, H)))
        d["cx"], d["cy"], d["head"] = W / 2, H / 2, H * 0.42
    d["bg"] = cv2.cvtColor(bg, cv2.COLOR_RGB2BGR)
    _LAYER_CACHE[img] = d
    return d


def plan_shots(segments, total):
    """segments: [(image, start_sec)] -> [(image, start, end, close_up)].
    Long shots are split into a wide part and a close-up part so the screen keeps changing."""
    segs = []
    for k, (img, st) in enumerate(segments):
        en = segments[k + 1][1] if k + 1 < len(segments) else total
        if segs and segs[-1][0] == img:                       # same picture twice in a row -> one shot
            segs[-1] = (img, segs[-1][1], en, False)
        else:
            segs.append((img, st, en, False))
    out = []
    for i, (img, st, en, _) in enumerate(segs):
        d = en - st
        parts = 1 if d < 8 else (2 if d < 15 else 3)
        for p in range(parts):
            out.append((img, st + d * p / parts, st + d * (p + 1) / parts, p % 2 == 1))
    return out


SPATIAL = os.getenv("SPATIAL_AUDIO", "1") != "0"
GHOST_FACE = None      # BGR picture of this story's ghost, flashed for a split second on jump scares
VHS = False            # "found footage" look for first-person stories


def _vhs(img_u8, f, sec):
    import cv2
    np = _np()
    out = img_u8.copy()
    out[::2] = (out[::2] * 0.82).astype("uint8")                     # scan lines
    out[..., 2] = np.roll(out[..., 2], 3, axis=1)                    # colour bleeding
    band = int((sec * 140) % (H + 60)) - 30                          # rolling tracking noise
    if 0 <= band < H - 12:
        noise = np.random.default_rng(f).integers(0, 255, (12, W, 3), dtype="uint8")
        out[band:band + 12] = (out[band:band + 12] * 0.4 + noise * 0.6).astype("uint8")
    cv2.putText(out, "REC", (48, 64), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 2, cv2.LINE_AA)
    if int(sec * 2) % 2 == 0:
        cv2.circle(out, (28, 53), 10, (0, 0, 230), -1)
    stamp = f"PLAY  00:{int(sec) // 60:02d}:{int(sec) % 60:02d}"
    cv2.putText(out, stamp, (W - 330, H - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    return out


def scene_clip_animated(segments, audio, out, idx, mood, talk=None):
    """talk: [(start, end, silent, emotion, text)] - when characters speak (mouth moves in sync with the words)."""
    np = _np()
    import cv2
    dur = duration(audio)
    talk = talk or []
    try:
        import animate
        voice_env = animate.voice_envelope(audio, FPS)
    except Exception:
        animate, voice_env = None, None
    brnd = np.random.default_rng(idx + 900)
    blinks, bt = [], brnd.uniform(0.8, 2.5)
    while bt < dur:
        blinks.append(bt)
        bt += brnd.uniform(2.5, 5.0)
    blinks += [tl[0] + 0.05 for tl in talk]
    looks, lt = [], 0.0
    while lt < dur:
        looks.append((lt, brnd.uniform(-0.35, 0.35), brnd.uniform(-0.2, 0.2)))
        lt += brnd.uniform(1.0, 2.6)
    gaze_now = [0.0, 0.0]
    n = max(1, int(round(dur * FPS)))
    shots = plan_shots(segments, dur)
    rnd = np.random.default_rng(idx + 50)
    flicker = (rnd.uniform(0, 1, 400) > 0.93).astype("float32") * rnd.uniform(0.4, 1, 400)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", audio, "-t", f"{dur:.2f}",
         "-vf", f"fade=t=in:st=0:d=0.4,fade=t=out:st={max(0, dur - 0.4):.2f}:d=0.4,format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "3500k", "-bufsize", "7000k",
         "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "2", out],
        stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    XF = 8                                                  # cross-fade frames between shots
    prev_last, cur_k, frame_in_shot = None, -1, 0
    fxi = SCENE_FX.get(idx, {})
    try:
        for f in range(n):
            sec = f / FPS
            k = next((i for i, s in enumerate(shots) if s[1] <= sec < s[2]), len(shots) - 1)
            img, st, en, close = shots[k]
            if k != cur_k:
                cur_k, frame_in_shot = k, 0
            L = _layers_for(img)
            t = min(1.0, max(0.0, (sec - st) / max(en - st, 0.1)))
            ease = 0.5 - 0.5 * math.cos(math.pi * t)
            direction = 1 if (idx + k) % 2 == 0 else -1
            shake = 0.0
            if mood == "scare" and sec < 0.6:
                shake = 7 * math.sin(sec * 90) * (1 - sec / 0.6)
            if mood in ("tense", "scare"):                  # hand-held camera
                shake += 2.2 * math.sin(sec * 6.1) + 1.4 * math.sin(sec * 11.3 + 1)
            for jt in fxi.get("jump", []):                  # camera jolts on a jump scare
                if 0 <= sec - jt < 0.7:
                    shake += 10 * math.sin((sec - jt) * 70) * (1 - (sec - jt) / 0.7)
            if close:                                       # slow push towards the face
                fx, fy = L["cx"], L["head"]
                bz = 1.32 + 0.08 * ease
            else:                                           # wide shot, gentle drift
                fx, fy = W / 2, H / 2
                bz = 1.04 + 0.06 * ease
            Mb = cv2.getRotationMatrix2D((fx, fy), 0, bz)
            Mb[0, 2] += (W / 2 - fx) * (bz - 1) / bz * (1 if close else 0) + direction * (ease - 0.5) * 22 + shake
            Mb[1, 2] += (H / 2 - fy) * (bz - 1) / bz * (1 if close else 0) + shake * 0.6
            frame = cv2.warpAffine(L["bg"], Mb, (W, H), borderMode=cv2.BORDER_REFLECT).astype("float32")
            if "fg" in L:
                mouth, emo, shape, speaking = 0.0, "", "a", False
                for (ta, tb, nar, em, tx) in talk:
                    if ta <= sec < tb:
                        emo = str(em or "").lower()
                        if not nar and voice_env is not None and f < len(voice_env):
                            mouth, speaking = float(voice_env[f]), True
                            if animate is not None:
                                shape = animate.viseme_at(tx, sec - ta, tb - ta)
                                if shape == "m":
                                    mouth = 0.0
                        break
                blink = 0.0
                for b0 in blinks:
                    if 0 <= sec - b0 < 0.2:
                        blink = math.sin(math.pi * (sec - b0) / 0.2)
                lx, ly = 0.0, 0.0
                for (t0_, gx_, gy_) in looks:
                    if t0_ <= sec:
                        lx, ly = gx_, gy_
                if not speaking and L.get("faces"):
                    lx += 0.45 if L["faces"][0]["mouth"][0] < W / 2 else -0.45
                if emo in ("scared", "whisper", "shout") or mood in ("tense", "scare"):
                    lx = 0.65 * math.sin(sec * 7) + 0.2 * math.sin(sec * 17)     # frightened darting eyes
                elif emo in ("sad", "crying"):
                    ly = 0.6
                gaze_now[0] += (lx - gaze_now[0]) * 0.4
                gaze_now[1] += (ly - gaze_now[1]) * 0.4
                tremble = math.sin(sec * 55) * 1.5 if emo in ("scared", "shout") else 0.0
                src = L["fg"]
                if animate is not None and L.get("faces"):
                    pic = animate.draw_face(L["fg_rgb"], L["faces"], blink, 0.0, "a", tuple(gaze_now))
                    pic = animate.draw_face(pic, L["faces"][:1], 0.0, mouth, shape)
                    src = cv2.cvtColor(np.clip(pic, 0, 255).astype("float32"), cv2.COLOR_RGB2BGR)
                fz = bz * (1.0 + 0.03 * ease) + 0.004 * math.sin(sec * 1.6)
                Mf = cv2.getRotationMatrix2D((fx, fy), 0.3 * math.sin(sec * 0.9), fz)
                Mf[0, 2] = Mb[0, 2] + direction * (ease - 0.5) * 26 - (fz - bz) * fx + tremble
                Mf[1, 2] = Mb[1, 2] - 2.0 * math.sin(sec * 1.1) - (fz - bz) * fy - 2.0 * mouth
                fgw = cv2.warpAffine(src, Mf, (W, H))
                aw = cv2.warpAffine(L["fg_a"], Mf, (W, H))[..., None]
                frame = frame * (1 - aw) + fgw * aw
            frame = grade(frame, f, sec, mood, flicker)
            for jt in fxi.get("jump", []):                  # the ghost's face flashes for a split second
                d_ = sec - jt
                if GHOST_FACE is not None and -0.04 <= d_ < 0.34:
                    a_ = 0.9 if d_ < 0.2 else 0.9 * (0.34 - d_) / 0.14
                    frame = frame * (1 - a_) + GHOST_FACE * a_
            for lt in fxi.get("flash", []):                 # lightning
                d_ = sec - lt
                if 0 <= d_ < 0.1 or 0.22 <= d_ < 0.3:
                    frame = frame * 0.35 + np.array([255, 245, 235], "float32") * 0.65
            if prev_last is not None and k > 0 and frame_in_shot < XF:
                a_ = (frame_in_shot + 1) / (XF + 1)
                frame = prev_last * (1 - a_) + frame * a_
            frame_in_shot += 1
            if f + 1 < n:
                nk = next((i for i, s in enumerate(shots) if s[1] <= (f + 1) / FPS < s[2]), len(shots) - 1)
                if nk != k:
                    prev_last = frame.copy()
            u8 = np.clip(frame, 0, 255).astype("uint8")
            if VHS:
                u8 = _vhs(u8, f, sec)
            ff.stdin.write(u8.tobytes())
        ff.stdin.close()
    except Exception:
        ff.kill()
        raise
    if ff.wait() != 0:
        raise RuntimeError(ff.stderr.read().decode()[-500:])
    return dur


def scene_clip_simple(segments, audio, out, idx, mood):
    """Backup: each picture as its own slow zoom, joined, with the scene sound."""
    dur = duration(audio)
    shots = plan_shots(segments, dur)
    parts = []
    for k, (img, st, en, close) in enumerate(shots):
        d = max(0.2, en - st)
        frames = int(d * FPS) + 1
        z = f"min(1.25+0.0006*on,1.35)" if close else ("min(1+0.0005*on,1.07)" if k % 2 == 0 else "max(1.07-0.0005*on,1)")
        p = os.path.join(WORK, f"seg_{idx:02d}_{k:02d}.mp4")
        run(["ffmpeg", "-y", "-loop", "1", "-i", img, "-t", f"{d:.3f}", "-vf",
             f"scale={W * 2}:{H * 2},zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
             f"eq=saturation=0.8:brightness=-0.03,vignette=PI/4,noise=alls=5:allf=t,format=yuv420p",
             "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", p])
        parts.append(p)
    lst = os.path.join(WORK, f"seg_{idx:02d}.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(x)}'\n" for x in parts)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", audio, "-t", f"{dur:.2f}",
         "-vf", f"fade=t=in:st=0:d=0.4,fade=t=out:st={max(0, dur - 0.4):.2f}:d=0.4,format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "3500k", "-bufsize", "7000k",
         "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "2", out])
    return dur


def _gem_helper(prompt):
    """the story assistants' Gemini: ONLY the lite model (its own free limit) - the models that WRITE the story are
    never used up by the assistants. None when there is no key / the lite limit is used up (offline rules then)."""
    key = env("GEMINI_API_KEY")
    if MOCK or not key:
        return None
    for model in [env("HELPER_MODEL") or "gemini-flash-lite-latest", "gemini-flash-lite-latest"][:1 if not env("HELPER_MODEL") else 2]:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0.2, "maxOutputTokens": 8000,
                                                         "responseMimeType": "application/json"}}, timeout=120)
            if not r.ok:
                log(f"  story assistant: {model} {r.status_code} - offline rules")
                continue
            parts_ = r.json()["candidates"][0]["content"]["parts"]
            txt = "".join(p_.get("text", "") for p_ in parts_ if not p_.get("thought"))
            if txt.strip():
                return txt
        except Exception as e:
            log(f"  story assistant: {model} {str(e)[:100]}")
    return None


def engine_scene_clip(eng, audio, out, idx):
    """V1.1 ANIM_MODE=cartoon: the three assistants (place / actions / match) + the cartoon animation engine;
    the clip is re-encoded exactly like the classic clips (same codec, fps, audio) so all clips join as before"""
    import story_engine
    raw = os.path.join(WORK, f"engine_{idx:02d}.mp4")
    llm = _gem_helper if env("ENGINE_GEMINI") != "0" else None
    story_engine.engine_clip(eng["scene"], eng["beats"], audio, raw, eng.get("chars") or [], W=W, H=H, fps=FPS,
                             llm=llm, log=log, idx=idx, designs=eng.get("designs"))
    dur = duration(audio)
    run(["ffmpeg", "-y", "-i", raw, "-i", audio, "-map", "0:v", "-map", "1:a", "-t", f"{dur:.2f}",
         "-vf", "format=yuv420p", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "3500k",
         "-bufsize", "7000k", "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "2", out])
    return dur


def scene_clip(segments, audio, out, idx, mood, talk=None, comp=None):
    if comp and comp.get("engine"):
        try:
            return engine_scene_clip(comp["engine"], audio, out, idx)
        except Exception as e:
            log(f"  cartoon scene {idx} failed ({str(e)[:150]}) - this scene is made the classic way")
    if comp and comp.get("manifest"):
        try:
            return character_clip(comp, audio, out)
        except Exception as e:
            log(f"  character scene {idx} failed ({str(e)[:150]}) - classic motion on its background")
    if env("SIMPLE_MOTION") == "1" or (MOCK and env("TEST_ANIM") != "1"):
        return scene_clip_simple(segments, audio, out, idx, mood)
    if comp and comp.get("cartoon25d"):
        try:
            import cartoon25d
            def _cut25(pic, w_, h_):
                from rembg import remove
                return np.array(remove(pic, session=cutout_session(), only_mask=True).convert("L").resize((w_, h_)))
            return cartoon25d.render_scene(
                segments, audio, out, idx, mood, talk=talk, meta=comp["cartoon25d"],
                W=W, H=H, FPS=FPS, SR=SR, scene_fx=SCENE_FX.get(idx), ghost_face=GHOST_FACE,
                vhs=VHS, vhs_fn=_vhs, cutout_fn=_cut25, log=log,
            )
        except Exception as e:
            log(f"  2.5D cartoon scene {idx + 1} failed ({str(e)[:150]}) - falling back to animated layers")
    try:
        return scene_clip_animated(segments, audio, out, idx, mood, talk)
    except Exception as e:
        log(f"  animation skipped ({str(e)[:150]}) - simple motion")
        return scene_clip_simple(segments, audio, out, idx, mood)


def ass_time(t):
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def split_subs(text, max_len=44):
    parts = [p.strip() for p in re.split(r"(?<=[।!?,\.])\s+", text) if p.strip()]
    out = []
    for p in parts:
        cur = ""
        for w in p.split():
            if cur and len(cur) + 1 + len(w) > max_len:
                out.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        if cur:
            out.append(cur)
    return out


def write_ass(segments, path, family, size=None, fs=(52, 54), margin_v=38, max_len=44):
    """segments: (start, dur, is_narrator, text). Narration white, dialogue yellow with the speaker's name.
    v101: KARAOKE - each word lights up as it is spoken (the words still to come are dim)."""
    w_, h_ = size or (W, H)
    kara = env("KARAOKE") != "0"
    sec_n, sec_t = ("&H00A8A8A8", "&H00507F8C") if kara else ("&H00FFFFFF", "&H0000E6FF")
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w_}
PlayResY: {h_}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Nar,{family},{fs[0]},&H00FFFFFF,{sec_n},&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,4,2,2,40,40,{margin_v},1
Style: Talk,{family},{fs[1]},&H0000E6FF,{sec_t},&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,4,2,2,40,40,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = []
    for start, dur, is_nar, text in segments:
        chunks = split_subs(text, max_len)
        who = "" if is_nar else SUB_NAME.get(text, "")
        for c, (s0, s1) in zip(chunks, extras.sub_times(text, dur, chunks)):   # in step with the real voice
            label = ("{\\c&H00FFC060&}" + who + ":{\\c&H0000E6FF&} ") if who else ""
            body = c
            words = c.split()
            if kara and len(words) > 1:
                cs = max(len(words) * 8, int((s1 - s0) * 100 * 0.92))    # (the last words never lag behind)
                wt = [max(2, len(w_)) for w_ in words]
                tot = float(sum(wt))
                body = " ".join("{\\kf" + str(max(6, int(cs * x / tot))) + "}" + w_ for w_, x in zip(words, wt))
                if who:
                    label = "{\\k0}" + label
            rows.append(f"Dialogue: 0,{ass_time(start + s0)},{ass_time(start + s1)},"
                        f"{'Nar' if is_nar else 'Talk'},,0,0,0,,{label}{body}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(rows) + "\n")


TIMELINE = ([], [])          # (start second of every part, every spoken line) of the last video
METERS = []                  # v70: the heartbeat films of this video and when each one shows
SUB_NAME, NAME_LOCAL = {}, {}  # line text -> speaker's name for the subtitles; english name -> name in the story
PORTRAIT = [None]            # the 9:16 Facebook version of the video
BADGE_COLORS = ((200, 0, 20), (255, 255, 255))


def hook_png(text, path):
    """the hook in big words at the top for the first seconds - most people watch the feed WITHOUT sound"""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if text:
        d = ImageDraw.Draw(img)
        rows, f, sz = extras._fit_text(d, text, FONT, W - 120, 78, lines_max=2)
        band = int(len(rows) * sz * 1.35 + 40)
        for y in range(band):                         # dark band fading down
            d.line([(0, y), (W, y)], fill=(0, 0, 0, int(190 * (1 - y / band) ** 0.6)))
        y = 20
        for r in rows:
            tw = d.textlength(r, font=f)
            d.text(((W - tw) / 2, y), r, font=f, fill=(255, 225, 0, 255), stroke_width=max(4, sz // 12),
                   stroke_fill=(120, 0, 0, 255))
            y += int(sz * 1.35)
    img.save(path)
    return path


def _clip_job(job):
    return scene_clip(*job)


# ===================== V8: AUTOMATIC CHARACTERS + FAST CINEMATIC COMPOSITOR (ANIM_MODE=character) ==========
MANIFESTS = []
CHAR_CACHE = os.path.join(HERE, "char_cache")       # pictures of the library, downloaded once per run
CLIP_CACHE = os.path.join(HERE, "clip_cache")       # finished character scenes (GitHub cache: resume after a stop)


def _char_image(prompt, ref_path, seed, w, h):
    """the library's picture maker = Cloudflare (acct 1 -> acct 2) -> Agnes AI backup (never paid - zerocost.py)"""
    if CF_QUOTA_OUT and not extras.agnes_ok():
        raise RuntimeError("free picture limit used up (4006)")
    ref = None
    if ref_path and os.path.exists(ref_path):
        ref = os.path.join(CHAR_CACHE, "_ref.jpg")         # the reference on its grey studio background, as JPEG
        im = Image.open(ref_path).convert("RGBA")
        flat = Image.new("RGB", im.size, (178, 178, 178))
        flat.paste(im, mask=im.split()[3])
        flat.save(ref, quality=92)
    return cf_request(CF_MODEL, prompt, ref, w=w, h=h, seed=seed)


def _char_upload(path, name):
    if MOCK or DRY_RUN:
        return ""
    return extras.gh_release_upload(path, name, tag="characters", ctype="image/png" if name.endswith(".png") else
                                    "image/jpeg", title="Character and background library")


def prepare_character_mode(story, scenes, cast, seed, slot_key=None, max_new=None):
    """Painted 2D Cartoon Studio: loads pre-built painted 2D characters, empty backgrounds, and transparent
    story props from assets/characters/ (and builds any missing ones if quota allows)."""
    import painted2d_studio as P2D
    os.makedirs(CHAR_CACHE, exist_ok=True)
    try:
        for f_ in glob.glob(os.path.join(CLIP_CACHE, "*.mp4")):
            if time.time() - os.path.getmtime(f_) > 2 * 86400:
                os.remove(f_)
    except Exception:
        pass
    special = STATE.get("special") or ""
    fixed = [str(c.get("name", "")).lower() for c in (series_cast(special, "") or []) if isinstance(c, dict)]
    key = str(slot_key or SLOT or dt.datetime.now(extras.IST).strftime("%Y-%m-%d@%H"))
    img_fn = None if (MOCK or (CF_QUOTA_OUT and not extras.agnes_ok())) else _char_image
    budget_imgs = int(max_new if max_new is not None else (env("PAINTED_2D_MAX_IMAGES") or 45))
    records, by_name, bgs, scene_props, stats = P2D.build_story_assets(
        story,
        ASSETS,
        CHAR_CACHE,
        image_fn=img_fn,
        upload_fn=_char_upload,
        slot_key=key,
        series_names=fixed,
        seed=seed,
        max_new_images=budget_imgs,
        log=log,
    )
    try:
        push_now([os.path.join(ASSETS, "characters")], "painted 2D character library")
    except Exception:
        pass
    mode_list = ", ".join(f"{r['id']}={r['mode']}" for r in records.values())
    n_props = sum(len(v) for v in scene_props.values())
    log(f"  Painted 2D Studio: {len(records)} characters ({mode_list}), "
        f"{len(set(b[1] for b in bgs))} backgrounds, {n_props} props - stats: {stats}")
    STATE["char_stats"] = stats
    return {"records": records, "by_name": by_name, "bgs": bgs, "props": scene_props, "stats": stats}


def _build_plan_painted2d_assets(plan, slot_key, max_new=45):
    """Build and save all missing painted 2D characters, empty backgrounds, and transparent props for a saved plan."""
    if not isinstance(plan, dict) or not isinstance(plan.get("story"), dict):
        return None
    import painted2d_studio as P2D
    story = _story_cast(plan)
    try:
        clean_story_text(story)
        fix_speakers(story)
        production_blueprint_with_writer_loop(story, plan.get("lang") or "bn")
    except Exception as e:
        log("  asset pre-scan note:", str(e)[:120])
    special = plan.get("special") or ""
    fixed = [str(c.get("name", "")).lower() for c in (series_cast(special, "") or []) if isinstance(c, dict)]
    seed = abs(hash(f"{slot_key}:{story.get('title', '')}")) % 900000 + 17
    img_fn = None if (MOCK or (CF_QUOTA_OUT and not extras.agnes_ok())) else _char_image
    records, _by_name, bgs, scene_props, stats = P2D.build_story_assets(
        story,
        ASSETS,
        CHAR_CACHE,
        image_fn=img_fn,
        upload_fn=_char_upload,
        slot_key=slot_key,
        series_names=fixed,
        seed=seed,
        max_new_images=max_new,
        log=log,
    )
    prep_dir = os.path.join(ASSETS, "painted2d_prep")
    os.makedirs(prep_dir, exist_ok=True)
    rep = {
        "slot": slot_key,
        "title": story.get("title", ""),
        "built_at": dt.datetime.now(extras.IST).isoformat(timespec="minutes"),
        "characters": {cid: {"mode": r.get("mode"), "expr": sorted((r.get("expr") or {}).keys())}
                       for cid, r in records.items()},
        "backgrounds_count": len(set(b[1] for b in bgs)),
        "props_count": sum(len(v) for v in scene_props.values()),
        "stats": stats,
    }
    rep_path = os.path.join(prep_dir, f"{slot_key.replace('@', '_')}.json")
    with open(rep_path, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    return rep

CINEMATIC_SHOTS_DIR = os.path.join(HERE, "assets", "cinematic_shots")


def _cinematic_slot_dir(slot_key):
    return os.path.join(CINEMATIC_SHOTS_DIR, str(slot_key or "latest").replace("@", "_").replace("/", "_"))


def _prune_old_cinematic_shots(keep_days=2):
    if not os.path.isdir(CINEMATIC_SHOTS_DIR):
        return
    cutoff = (dt.datetime.now(extras.IST).date() - dt.timedelta(days=keep_days)).isoformat()
    for name in os.listdir(CINEMATIC_SHOTS_DIR):
        full = os.path.join(CINEMATIC_SHOTS_DIR, name)
        if os.path.isdir(full) and len(name) >= 10 and name[:10] < cutoff:
            try:
                shutil.rmtree(full)
            except Exception:
                pass


def _cinematic_framing_directive(g, n_groups, first, people, mood):
    """Film-director camera shot variety matching realistic Bengali painted horror dramas."""
    emo = str((first or {}).get("emotion") or "").lower()
    spk = str((first or {}).get("speaker") or "").lower()
    is_dialogue = bool(spk) and not spk.startswith("narrat")
    n_ppl = len(people or [])
    if emo in ("scared", "shout", "crying", "angry") or (first or {}).get("jump_scare"):
        return ("Intimate dramatic close-up portrait shot of the character's expressive face and eyes, "
                "strong chiaroscuro lantern and moonlight rim lighting, deep shadows behind.")
    if g == 0:
        return ("Wide cinematic establishing shot showing the full moody environment, authentic Bengal architecture, "
                "weather atmosphere, and the character naturally grounded inside the scene.")
    if is_dialogue and n_ppl <= 1:
        return ("Dramatic medium close-up portrait of the speaking character, natural realistic Bengali facial expression, "
                "shallow depth of field with dark atmospheric background.")
    if n_ppl == 2:
        return ("Cinematic medium two-shot, both characters naturally framed facing each other in realistic conversation, "
                "warm lantern key light and cool dark shadows.")
    if mood in ("scare", "tense") and g % 2 == 1:
        return ("Atmospheric low-angle cinematic suspense shot, dramatic looming shadows, mist and eerie rim lighting, "
                "strong foreground-to-background depth.")
    return ("Cinematic medium action shot capturing the character's hands, props and posture naturally integrated into "
            "the moody dark painted environment.")


def _plan_cinematic_shots(story, budget=None):
    """Compute the exact shot list for every scene of a story (shared by 2 AM prep, 3:30 AM backup & video run)."""
    scenes = (story.get("scenes") or [])[:120]
    if budget is None:
        budget = int(env("MAX_IMAGES") or (64 if LONG_MIN > 16 else 48))
    scene_lines = [[ln for ln in (s.get("lines") or []) if str(ln.get("text", "")).strip()] for s in scenes]
    total_lines = sum(len(x) for x in scene_lines) or 1
    planned = []
    for i, (s, lines) in enumerate(zip(scenes, scene_lines)):
        want = max(1, min(len(lines), round(len(lines) * budget / total_lines))) if lines else 1
        groups = [lines[round(g * len(lines) / want):round((g + 1) * len(lines) / want)] for g in range(want)] or [[]]
        _pspec = s.get("production_spec") if isinstance(s.get("production_spec"), dict) else {}
        _ps_props = ", ".join(str(x) for x in (_pspec.get("props") or [])[:6] if x)
        _ps_lines = {int(ls_["line"]): ls_ for ls_ in (_pspec.get("line_specs") or [])
                     if isinstance(ls_, dict) and isinstance(ls_.get("line"), int)}
        for g, grp in enumerate(groups):
            first = key_line(grp) if grp else {}
            pic = first.get("image") if isinstance(first.get("image"), dict) else {}
            first_idx = lines.index(first) if first in lines else -1
            ls_meta = _ps_lines.get(first_idx) or {}
            action = pic.get("prompt") or ls_meta.get("visual_detail") or first.get("shot") or s.get("action", "")
            if _ps_props and _ps_props.lower() not in action.lower():
                action = f"{action}. Key story objects visible naturally in scene: {_ps_props}"
            said = " ".join(str(x.get("en", "")).strip() for x in grp if x.get("en"))[:420]
            if said:
                action = (f"{action}. It must show exactly what is being told: \"{said}\". Same place, time of "
                          f"day and light as the story ({s.get('place', '')})")
            names = pic.get("characters") if isinstance(pic.get("characters"), list) else s.get("characters")
            people = [x for x in (pic.get("people") or []) if isinstance(x, dict) and x.get("name")]
            spk_name = str(first.get("speaker") or "").strip()
            spk_valid = spk_name if spk_name and not spk_name.lower().startswith("narrat") else ""
            if people and len(people) > 2:
                pri = [x for x in people if spk_valid and str(x["name"]).lower() == spk_valid.lower()]
                rest = [x for x in people if x not in pri]
                people = (pri + rest)[:2]
            elif not people and isinstance(names, list) and len(names) > 2:
                pri = [n_ for n_ in names if spk_valid and str(n_).lower() == spk_valid.lower()]
                rest = [n_ for n_ in names if n_ not in pri]
                names = (pri + rest)[:2]
            framing = _cinematic_framing_directive(g, len(groups), first, people, s.get("mood", "creepy"))
            if people:
                side_ = lambda x: (0 if "left" in str(x.get("where", "")).lower() else
                                   2 if "right" in str(x.get("where", "")).lower() else 1)
                people = sorted(people, key=side_)
                n_ = len(people)
                desc = "; ".join(
                    f"{x['name']} is {x.get('pose', '')} {x.get('where', '')}, {x.get('doing', '')}, face: {x.get('feeling', '')}"
                    for x in people[:2])
                action = (f"{framing} EXACTLY {n_} {'figure' if n_ == 1 else 'figures'} in the picture, no one else, "
                          f"nobody appears twice. {desc}. {action}")
                names = [x["name"] for x in people]
            elif isinstance(names, list) and 1 <= len(names) <= 2:
                n_ = len(names)
                action = f"{framing} EXACTLY {n_} {'figure' if n_ == 1 else 'figures'} in the picture ({', '.join(names)}). {action}"
            else:
                action = f"{framing} {action}"
            planned.append({
                "scene": i,
                "group": g,
                "fname": f"shot_{i:02d}_{g:02d}.jpg",
                "action": action,
                "place": s.get("place", ""),
                "names": names,
                "grp_len": max(1, len(grp)),
            })
    return planned


def _cinematic_shots_missing(plan, slot_key):
    """Check whether all planned cinematic shots already exist in assets/cinematic_shots/<slot_key>/."""
    if not isinstance(plan, dict) or not isinstance(plan.get("story"), dict):
        return {"complete": True, "missing": [], "total": 0}
    sdir = _cinematic_slot_dir(slot_key)
    planned = _plan_cinematic_shots(_story_cast(plan))
    missing = [p["fname"] for p in planned if not (os.path.exists(os.path.join(sdir, p["fname"])) and os.path.getsize(os.path.join(sdir, p["fname"])) > 2000)]
    return {"complete": len(missing) == 0, "missing": missing, "total": len(planned)}


def _build_plan_cinematic_shots(plan, slot_key, max_new=68):
    """Pre-build all realistic cinematic painted 2D shots for a story at 2:00 AM / 3:30 AM (CF1 -> CF2 -> Agnes AI)."""
    if not isinstance(plan, dict) or not isinstance(plan.get("story"), dict):
        return None
    _prune_old_cinematic_shots(keep_days=2)
    story = _story_cast(plan)
    try:
        clean_story_text(story)
        fix_speakers(story)
        production_blueprint_with_writer_loop(story, plan.get("lang") or "bn")
    except Exception as e:
        log("  cinematic shot pre-scan note:", str(e)[:120])
    sdir = _cinematic_slot_dir(slot_key)
    os.makedirs(sdir, exist_ok=True)
    cast = Cast(story)
    seed = abs(hash(f"{slot_key}:{story.get('title', '')}")) % 900000 + 23
    cast_p = os.path.join(sdir, "cast.jpg")
    if os.path.exists(cast_p) and os.path.getsize(cast_p) > 2000:
        cast.ref = cast_p
        log(f"  cast sheet loaded from cache ({slot_key})")
    else:
        log(f"  making cast reference sheet for {slot_key} ...")
        ok_cast = make_cast_sheet(cast, cast_p, seed)
        log(f"  cast reference sheet {'ready' if ok_cast else 'skipped (using text descriptions)'}")
    planned = _plan_cinematic_shots(story)
    made, hits, failed = 0, 0, 0
    for idx_p, item in enumerate(planned):
        out_p = os.path.join(sdir, item["fname"])
        if os.path.exists(out_p) and os.path.getsize(out_p) > 2000:
            hits += 1
            continue
        if made >= max_new:
            break
        if CF_QUOTA_OUT and not extras.agnes_ok():
            log("  all free picture providers (CF1, CF2, Agnes) used up/stopped - saving progress so far")
            break
        log(f"  cinematic shot {idx_p + 1}/{len(planned)} ({item['fname']}) ...")
        if make_image(cast, item["action"], item["place"], item["names"], out_p, seed + idx_p * 13):
            made += 1
            if made % 12 == 0:
                try:
                    push_now([CINEMATIC_SHOTS_DIR], f"cinematic 2D shots checkpoint ({slot_key}: {made} new)")
                except Exception:
                    pass
        else:
            failed += 1
            if failed >= 5 and made == 0:
                log("  5 shots failed in a row - stopping early so the run does not hang")
                break
    rep = {
        "slot": slot_key,
        "title": story.get("title", ""),
        "built_at": dt.datetime.now(extras.IST).isoformat(timespec="minutes"),
        "total_shots": len(planned),
        "made": made,
        "hits": hits,
        "failed": failed,
        "missing": sum(1 for it in planned if not (os.path.exists(os.path.join(sdir, it["fname"])) and os.path.getsize(os.path.join(sdir, it["fname"])) > 2000)),
    }
    with open(os.path.join(sdir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    return rep



def character_clip(comp, audio, out):
    """one character scene; a finished scene is kept in CLIP_CACHE so a stopped run does not render it again"""
    import hashlib
    import characters
    import compositor
    m = comp["manifest"]
    os.makedirs(CLIP_CACHE, exist_ok=True)
    h_ = hashlib.sha1((json.dumps(m, sort_keys=True, default=str) + str(os.path.getsize(audio))).encode()).hexdigest()[:16]
    cached = os.path.join(CLIP_CACHE, f"{h_}.mp4")
    if os.path.exists(cached) and os.path.getsize(cached) > 1000:
        shutil.copy(cached, out)
        log(f"  scene {m['id']}: taken from the checkpoint (already rendered)")
        return duration(audio)
    lib = characters.Library(ASSETS, CHAR_CACHE, log=log)
    q = "FAST" if env("SIMPLE_MOTION") == "1" else (env("ANIM_QUALITY") or "BALANCED")
    compositor.render_scene(m, comp["records"], lib, audio, out, W=W, H=H, FPS=FPS, SR=SR, quality=q, log=log)
    try:
        shutil.copy(out, cached)
    except Exception:
        pass
    return duration(audio)


def anim_test_run():
    """the cinematic test of the new animation engine on GitHub's computer: the video + its measured report go to
    your Telegram (and stay 3 days as a run artifact). Nothing is posted anywhere."""
    import animation_test
    rep = animation_test.run(log=log)
    q = rep.get("quality", {})
    txt = (f"🎬 অ্যানিমেশন টেস্ট ({rep['duration']:.0f} সেকেন্ড, {rep['resolution']}, {rep['fps']} fps) - কিছু প্রকাশ হয়নি।\n"
           f"রেন্ডার: {rep['render_seconds']:.0f} সেকেন্ড ({rep['cpu_cores']} CPU, {rep['speed_x_realtime']}x) · RAM {rep['peak_ram_mb']} MB\n"
           + "\n".join(f"{'✅' if v.get('pass') else '❌'} {k}" for k, v in q.items() if isinstance(v, dict)))
    vid = os.path.join(animation_test.OUT, "animation_test.mp4")
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    try:
        if tok and chat and os.path.exists(vid) and os.path.getsize(vid) < 48_000_000:
            with open(vid, "rb") as f:
                requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": chat, "caption": txt[:1000]},
                              files={"video": ("animation_test.mp4", f, "video/mp4")}, timeout=300)
        else:
            _tg_text(txt)
    except Exception as e:
        log("  animation test not sent to Telegram:", str(e)[:120])
    return rep


def art_test_run():
    """2.5D: real AI pictures for a human, a young man and a ghost + the hut's background, cut, checked, animated;
    the contact sheet, the sample video and the report go to your Telegram. Nothing is posted."""
    import art_test
    if CF_QUOTA_OUT:
        _tg_text("⚠️ art test: Cloudflare-এর আজকের ফ্রি সীমা শেষ - কাল আবার চালান।")
        return None
    rep = art_test.run(_cutout_image, llm=_gem_helper if env("GEMINI_API_KEY") else None, log=log,
                       budget=int(env("ART_MAX_IMAGES") or 60))
    g = rep["generation"]
    lines = [f"🎨 2.5D art test - কিছু প্রকাশ হয়নি। ছবি তৈরি: {g['made']}" + (" (ফ্রি সীমায় থেমেছে - বাকিটা পরের বার)" if g["paused"] else "")]
    if g.get("blocker"):
        lines.append(f"⛔ আটকে গেছে: {g['blocker']}")
    for n, r in g["characters"].items():
        lines.append(f"{'✅' if r['status'] == 'ready' else '⚠️'} {n}: {r['status']}" + (f" - {'; '.join(r['problems'][:2])}" if r["problems"] else ""))
    lines.append(f"🏠 background: {g['plates'].get('house_interior', 'not made')}")
    for s_ in rep["scenes"]:
        lines.append(f"🎬 {s_['id']}: " + (", ".join(f"{k}={v}" for k, v in (s_.get("drawn_by") or {}).items()) or str(s_.get("error"))))
    txt = "\n".join(lines)
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    try:
        if tok and chat:
            if rep.get("sheet") and os.path.exists(rep["sheet"]):
                with open(rep["sheet"], "rb") as f:
                    requests.post(f"https://api.telegram.org/bot{tok}/sendDocument", data={"chat_id": chat, "caption": "সব ছবি + কাটা অংশ"},
                                  files={"document": ("art_sheet.jpg", f, "image/jpeg")}, timeout=180)
            if rep.get("poses") and os.path.exists(rep["poses"]):
                with open(rep["poses"], "rb") as f:
                    requests.post(f"https://api.telegram.org/bot{tok}/sendDocument", data={"chat_id": chat, "caption": "জোড়া লাগানো চরিত্র: ভঙ্গি"},
                                  files={"document": ("art_poses.jpg", f, "image/jpeg")}, timeout=180)
            if rep.get("video") and os.path.exists(rep["video"]) and os.path.getsize(rep["video"]) < 48_000_000:
                with open(rep["video"], "rb") as f:
                    requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": chat, "caption": txt[:1000]},
                                  files={"video": ("art_test.mp4", f, "video/mp4")}, timeout=300)
            else:
                _tg_text(txt)
    except Exception as e:
        log("  art test not sent to Telegram:", str(e)[:120])
    try:                                              # the made parts are kept (never made twice)
        push_now([os.path.join(HERE, "assets", "cartoon_parts")], "2.5D character parts")
    except Exception:
        pass
    return rep


def char_sheet_run():
    """ORIGINAL 2D character sheets (Cloudflare only, the ORIGINAL reference given): front A-pose, true side,
    standing, sitting, talking, pointing, one 4-frame walk cycle. CHAR_SHEET_CHARACTER = one name (e.g. Hari) draws
    only that character. Every passed picture is saved and pushed at once; the free limit (HTTP 429) stops the run
    cleanly and the report says what is generated / failed / pending. Nothing is posted, nothing is approved."""
    import char_sheet
    only = env("CHAR_SHEET_CHARACTER").strip() or None
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    try:
        people = [c for c in char_sheet.cast() if not only or only.lower() in (c["name"].lower(), c["id"].lower())]
        if only and not people:
            _tg_text(f"⚠️ character sheet: '{only}' নামে কোনো চরিত্র নেই - Hari, Saraswati বা Kishori লিখুন।")
            return None
        est = char_sheet.estimate(people)
        _tg_text("🎨 চরিত্রের ছবি শুরু হচ্ছে: " + ", ".join(c["name"] for c in people) +
                 f"\nবাকি ছবি: {est['pictures_missing']}টা ("
                 + "; ".join(f"{n}: {len(v)}" for n, v in est["per_character"].items()) + ")"
                 + f"\nআনুমানিক খরচ: প্রায় {est['neurons_if_all_pass_first_time']} neuron (সব প্রথমবারে ঠিক হলে), "
                 f"সর্বোচ্চ প্রায় {est['neurons_if_every_picture_needs_2_redraws']} (প্রতিটা ২ বার আবার আঁকা লাগলে)। "
                 "দৈনিক ফ্রি সীমা 10,000 neuron, আজ কতটা খরচ হয়ে গেছে Cloudflare এই program-কে জানায় না "
                 "(Cloudflare dashboard-এ দেখা যায়)। সীমা প্রতিদিন রাত 00:00 UTC (ভারতে সকাল 5:30)-এ নতুন হয়।")
    except Exception as e:
        log("  char_sheet estimate skipped:", str(e)[:120])

    def saved(name, view):                            # every passed picture reaches the repo at once
        try:
            push_now([os.path.join(HERE, "assets", "cartoon_parts")], f"character sheet: {name} {view}")
        except Exception:
            pass
    rep = char_sheet.run(_cutout_image, log=log, budget=int(env("ART_MAX_IMAGES") or 45), only=only, on_saved=saved)
    names = {"front": "সামনে", "side": "পাশ", "stand": "দাঁড়ানো", "sit": "বসা", "talk": "কথা", "point": "আঙুল", "walk": "হাঁটা"}
    lines = [f"🎨 চরিত্রের ছবি - কিছু প্রকাশ হয়নি। এবার নতুন ছবি: {rep['made']}"
             + (" - ⛔ Cloudflare-এর আজকের ফ্রি সীমা শেষ (HTTP 429), পরিষ্কারভাবে থেমেছে" if rep["paused"] else "")]
    for n, r in rep["characters"].items():
        if not r["drawn_this_run"] and only:
            continue
        lines.append(f"\n• {n}: " + ("সম্পূর্ণ - আপনার চোখে দেখে অনুমোদনের অপেক্ষায়" if r["state"].startswith("COMPLETE")
                                       else "অসম্পূর্ণ - ready নয়, অনুমোদিত নয়"))
        lines.append("  ✅ তৈরি: " + (", ".join(names[v] for v in r["generated"]) or "-"))
        lines.append("  ❌ বাতিল: " + (", ".join(names[v] for v in r["failed"]) or "-"))
        lines.append("  ⏳ বাকি: " + (", ".join(names[v] for v in r["pending"]) or "-"))
        if r["generated"] and not r["pending"] and not r["failed"]:
            lines.append("  প্রস্তাব: " + ("2D cut-out চলতে পারে" if str(r.get("suggestion", "")).startswith("2D CUT-OUT")
                                          else "সম্পূর্ণ-ভঙ্গির 2D অ্যানিমেশন লাগবে") + " (আপনার চোখই ঠিক করবে)")
    lines.append("\nআপনার চোখে দেখে অনুমোদন না দেওয়া পর্যন্ত কোনো চরিত্র ব্যবহার হবে না।")
    try:
        if tok and chat:
            _tg_text("\n".join(lines))
            sel_pages = [p_ for p_ in rep["pages"] if not only or os.path.basename(p_).lower().startswith(only.lower())]
            for pg in sel_pages:
                if pg and os.path.exists(pg):
                    with open(pg, "rb") as f:
                        requests.post(f"https://api.telegram.org/bot{tok}/sendDocument", data={"chat_id": chat,
                                      "caption": os.path.basename(pg)}, files={"document": (os.path.basename(pg), f, "image/jpeg")},
                                      timeout=180)
            for z in rep.get("zips", []):                 # every generated picture, as files
                if z and os.path.exists(z) and os.path.getsize(z) < 48_000_000 and (not only or os.path.basename(z).lower().startswith(only.lower())):
                    with open(z, "rb") as f:
                        requests.post(f"https://api.telegram.org/bot{tok}/sendDocument", data={"chat_id": chat,
                                      "caption": os.path.basename(z)}, files={"document": (os.path.basename(z), f, "application/zip")},
                                      timeout=300)
            for v in rep["videos"]:
                if v and os.path.exists(v) and (not only or os.path.basename(v).lower().startswith(only.lower())):
                    with open(v, "rb") as f:
                        requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": chat,
                                      "caption": os.path.basename(v)}, files={"video": (os.path.basename(v), f, "video/mp4")},
                                      timeout=300)
    except Exception as e:
        log("  character sheets not sent to Telegram:", str(e)[:120])
    try:                                              # engine 2: the passed pictures go into the permanent library
        from engine2 import library as LIB_
        LIB_.sync(log=log)
    except Exception as e:
        log("  character library not updated:", str(e)[:120])
    try:                                              # the pages + report (the pictures were pushed one by one)
        push_now([os.path.join(HERE, "assets", "cartoon_parts"), os.path.join(HERE, "assets", "character_library")],
                 "character sheets")
    except Exception:
        pass
    return rep


def hybrid_test_run():
    """ENGINE 2 hybrid test: the permanent library + the hybrid characters (preview of the technically valid,
    NOT approved assets - every frame marked), an action demo per character and one story scene through the existing
    scene pipeline. No image is generated, nothing is published, no history is changed."""
    from engine2 import preview
    rep = preview.run(log=log)
    lines = ["🎬 Engine 2 (hybrid 2D) পরীক্ষা - কোনো ছবি তৈরি হয়নি, কিছু প্রকাশ হয়নি। সব ভিডিওতে 'PREVIEW - NOT APPROVED' লেখা।"]
    for n, c in rep["characters"].items():
        if not c.get("loaded"):
            lines.append(f"• {n}: চরিত্র তৈরি করা যায়নি (asset নেই বা পরীক্ষায় ব্যর্থ)")
            continue
        q = c.get("demo_qa") or {}
        miss = [a for a, v in (c.get("actions") or {}).items() if str(v).startswith("MISSING")]
        lines.append(f"• {n}: পদ্ধতি - cut-out {'আছে' if c['methods']['cutout'] else 'নেই'}, সম্পূর্ণ-ভঙ্গির ছবি "
                     f"{len(c['methods']['full_pose'])}টা; ডেমো ভিডিও " + ("কারিগরি পরীক্ষা ✅" if q.get("pass") else f"❌ {q.get('problems')}")
                     + (f"; বাকি action: {', '.join(miss)}" if miss else ""))
    sc = rep.get("scene") or {}
    lines.append("• গল্পের দৃশ্য: " + (("কারিগরি পরীক্ষা ✅ " if (sc.get("qa") or {}).get("pass") else "❌ ") + str((sc.get("qa") or {}).get("metrics", {}))
                                     if sc.get("video") else f"❌ {sc.get('error')}"))
    lines.append("কারিগরি পরীক্ষা মানে শিল্পমানের অনুমোদন নয়। অনুমোদন শুধু আপনি দেন (APPROVALS.json)।")
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    try:
        if tok and chat:
            _tg_text("\n".join(lines))
            vids = [c.get("demo") for c in rep["characters"].values() if c.get("demo")] + [sc.get("video")]
            for v in vids:
                if v and os.path.exists(v) and os.path.getsize(v) < 48_000_000:
                    with open(v, "rb") as f:
                        requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": chat,
                                      "caption": os.path.basename(v)}, files={"video": (os.path.basename(v), f, "video/mp4")},
                                      timeout=300)
    except Exception as e:
        log("  hybrid test not sent to Telegram:", str(e)[:120])
    try:
        push_now([os.path.join(HERE, "assets", "character_library")], "character library (hybrid test)")
    except Exception:
        pass
    return rep


def pose_art_run():
    """ENGINE 2 POSE-FIRST artwork, step 1 ONLY (manual, Hari only): SIX complete, NEW pictures of Hari made by
    Cloudflare flux-2-klein-4b from the ORIGINAL reference - master A-pose, right arm 45 / 90 / 120 degrees, both arms
    raised, index-finger pointing - at the largest size the model allows (1280 x 1920). The provider's files are kept
    byte for byte. Any API error (HTTP 429 included) STOPS the run and the exact error is reported: no substitute,
    no mock, no old artwork. Then a labelled contact sheet and an old-vs-new comparison sheet. NO segmentation, NO rig,
    NO arm-lift test until the owner approves. Nothing is approved, nothing is published."""
    import cv2
    import char_sheet
    from engine2 import posefirst as PF
    if MOCK:
        log("  pose_art: refused in MOCK mode (no mock picture may ever stand in for generated artwork)")
        return None
    who = (env("CHAR_SHEET_CHARACTER") or "Hari").strip()
    if who.lower() != "hari":
        _tg_text(f"⚠️ pose_art: এখন শুধু Hari। '{who}' চালানো হয়নি।")
        return None
    rec = next(c for c in char_sheet.cast() if c["id"] == "hari")
    ref = cv2.imread(os.path.join(HERE, "assets", "character_library", "hari", "v1", "reference", "original.png"), cv2.IMREAD_UNCHANGED)
    if ref is None:
        _tg_text("⚠️ pose_art: Hari-র আসল reference ছবি পাওয়া যায়নি - কিছু তৈরি হয়নি।")
        return None
    ids = list(PF.SIX)
    store = PF.Store("hari")
    store.idx.pop("_stopped_by_error", None)
    store.idx.pop("_paused", None)
    missing = [p for p in ids if store.status(p) != "generated"]
    est = PF.estimate(missing)
    _tg_text(f"🎨 Hari - নতুন pose-first ছবি: {len(missing)}টা বাকি ({', '.join(missing) or '-'})\n"
             f"আকার 1280×1920 (এই মডেলে এক পাশে সর্বোচ্চ 1920 px)। আনুমানিক খরচ প্রায় {est['neurons_if_all_pass_first_time']} "
             f"neuron (সব প্রথমবারে ঠিক হলে), সর্বোচ্চ প্রায় {est['neurons_if_every_picture_needs_a_second_try']}। "
             "কোনো API ত্রুটি / HTTP 429 হলে run থেমে যাবে এবং আসল ত্রুটি জানানো হবে - কোনো বিকল্প ছবি নয়।")

    def saved(pid):
        try:
            push_now([os.path.join(HERE, "assets", "character_art")], f"pose-first artwork (NEW, not approved): hari {pid}")
        except Exception:
            pass

    def generate(prompt, ref_p, seed, w, h):          # Cloudflare only; never another provider
        return _cf_request_all(CF_MODEL, prompt, ref_p, w, h, seed)
    made = PF.make(rec, ref, generate, ids, store, log=log, on_saved=saved)
    out = os.path.join(HERE, "work", "pose_art", "hari")
    os.makedirs(out, exist_ok=True)
    cs = PF.contact_sheet(store, os.path.join(out, "Hari_NEW_six_poses_contact_sheet.jpg"))
    cmp_ = PF.comparison_sheet(store, ref, os.path.join(out, "Hari_OLD_vs_NEW_comparison.jpg"))
    st = {p: store.status(p) for p in ids}
    originals = {p: (store.idx.get(p) or {}).get("original_file") for p in ids}
    rep = {"made_this_run": made, "stopped_by_error": store.idx.get("_stopped_by_error"), "status": st,
           "classification": {
               "old_artwork": "assets/character_library/hari/v1/reference/original.png (576x1024) - used ONLY as the identity input",
               "newly_generated": {p: f for p, f in originals.items() if f},
               "mock_or_test_artwork": "none (no mock picture is ever used in this mode)",
               "approved_artwork": "none - waiting for the owner's visual approval"},
           "contact_sheet": cs, "comparison_sheet": cmp_, "estimate": est, "approved": False}
    with open(os.path.join(out, "pose_art_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1, default=str)
    with open(os.path.join(store.poses, "pose_art_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1, default=str)
    import shutil as sh_
    for fp in (cs, cmp_):
        sh_.copy(fp, os.path.join(store.poses, os.path.basename(fp)))
    try:
        push_now([os.path.join(HERE, "assets", "character_art")], "pose-first artwork: hari (sheets + report)")
    except Exception:
        pass
    err = rep["stopped_by_error"]
    lines = [f"🎨 Hari pose-first ধাপ ১: এই run-এ {made}টা নতুন ছবি তৈরি হয়েছে।",
             "• " + ", ".join(f"{PF.LABELS[p]}: {'✅ তৈরি' if v == 'generated' else ('⚠️ তৈরি, স্বয়ংক্রিয় পরীক্ষায় ব্যর্থ' if v == 'failed' else '… হয়নি')}"
                              for p, v in st.items())]
    if err:
        lines.append(f"⛔ run থেমেছে - {err['pose']}: {err['error']}")
    lines += ["পুরোনো ছবি: শুধু পরিচয়ের input। নতুন ছবি: উপরের তালিকা। Mock ছবি: নেই। অনুমোদিত ছবি: নেই।",
              "Segmentation, rig, arm-lift - আপনার অনুমোদনের পরে।"]
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    try:
        if tok and chat:
            _tg_text("\n".join(lines))
            files = [cs, cmp_] + [os.path.join(store.poses, f) for f in originals.values() if f]
            for fp in files:
                if fp and os.path.exists(fp) and os.path.getsize(fp) < 45_000_000:
                    with open(fp, "rb") as fh:            # as a DOCUMENT: Telegram keeps the full resolution
                        requests.post(f"https://api.telegram.org/bot{tok}/sendDocument",
                                      data={"chat_id": chat, "caption": os.path.basename(fp)},
                                      files={"document": (os.path.basename(fp), fh)}, timeout=300)
    except Exception as e:
        log("  pose art not sent to Telegram:", str(e)[:120])
    return rep


def rig_test_run():
    """ENGINE 2 rig test (manual only): Hari's skeletal rig (Rigby2D AutoRig + bending meshes + IK, built once from the
    ORIGINAL reference, assets/character_rigs/hari) is animated and checked: poses, a six-phase walk cycle, hand and
    foot close-ups, a 720p proof video with lip-sync from a real voice (Rhubarb), a technical QA report. No image is
    generated, no Cloudflare call, nothing is published, no history / schedule / website is changed."""
    import glob
    import subprocess as sp_
    rb = os.path.join(HERE, "work", "tools", "rhubarb")
    if not os.environ.get("RHUBARB_BIN"):
        try:                                               # Rhubarb Lip Sync 1.14.0 (MIT) - the official Linux release
            os.makedirs(os.path.dirname(rb), exist_ok=True)
            z = os.path.join(HERE, "work", "tools", "rh.zip")
            if not glob.glob(os.path.join(HERE, "work", "tools", "Rhubarb*", "rhubarb")):
                r = requests.get("https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/"
                                 "Rhubarb-Lip-Sync-1.14.0-Linux.zip", timeout=120)
                r.raise_for_status()
                open(z, "wb").write(r.content)
                sp_.run(["unzip", "-q", "-o", z, "-d", os.path.join(HERE, "work", "tools")], check=True)
            found = glob.glob(os.path.join(HERE, "work", "tools", "Rhubarb*", "rhubarb"))
            if found:
                os.chmod(found[0], 0o755)
                os.environ["RHUBARB_BIN"] = found[0]
        except Exception as e:
            log("  rhubarb not available (amplitude lip-sync used instead):", str(e)[:120])
    from engine2.rigby import proof
    cid = (env("RIG_CHARACTER") or "hari").strip().lower()
    rep = proof.run(cid, log=log)
    c = rep["checks"]
    lines = [f"🦴 Engine 2 rig পরীক্ষা: {cid} - কোনো ছবি তৈরি হয়নি, Cloudflare ব্যবহার হয়নি, কিছু প্রকাশ হয়নি।",
             "সব ভিডিওতে 'PREVIEW - NOT APPROVED' লেখা।",
             f"• কারিগরি পরীক্ষা: {'✅ সমস্যা পাওয়া যায়নি' if rep['technical_pass'] else '❌ ' + '; '.join(rep['problems'][:6])}",
             f"• হাঁটার সময় মাটিতে থাকা পা পিছলায় (px/ফ্রেম): {c.get('foot_slide_px_per_frame_at_rig_scale')}",
             f"• ফ্রেমে চরিত্রের উচ্চতা: {c.get('character_height_share_of_frame')}",
             f"• ঠোঁট মেলানো: {c.get('lip_sync')}",
             "সীমাবদ্ধতা: " + " | ".join(rep.get("known_limits", [])[:3]),
             "কারিগরি পরীক্ষা শিল্পমানের অনুমোদন নয়। অনুমোদন শুধু আপনি দেবেন।"]
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    try:
        if tok and chat:
            _tg_text("\n".join(lines))
            for v in (rep["files"].get("proof_video"), rep["files"].get("walk_slow")):
                if v and os.path.exists(v) and os.path.getsize(v) < 48_000_000:
                    with open(v, "rb") as f:
                        requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": chat,
                                      "caption": os.path.basename(v)}, files={"video": (os.path.basename(v), f, "video/mp4")},
                                      timeout=300)
            out = os.path.dirname(rep["files"]["proof_video"])
            for img in ("I_walk_cycle.png", "K_hands_feet_closeups.png", "D_rig_joints.png"):
                fp = os.path.join(out, img)
                if os.path.exists(fp) and os.path.getsize(fp) < 9_000_000:
                    with open(fp, "rb") as f:
                        requests.post(f"https://api.telegram.org/bot{tok}/sendDocument", data={"chat_id": chat, "caption": img},
                                      files={"document": (img, f, "image/png")}, timeout=300)
    except Exception as e:
        log("  rig test not sent to Telegram:", str(e)[:120])
    return rep



# ===================================================================================================== engine 2 MVP
# Three more TEST modes (manual only, like rig_test): nothing is generated (no Cloudflare), nothing is published, no
# history / schedule / website is changed. HYBRID_2D_MODE does not switch anything on - production never reads it.
def _e2_send(lines, files=()):
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return
    try:
        _tg_text("\n".join(lines))
        for fp in files:
            if fp and os.path.exists(fp) and os.path.getsize(fp) < 48_000_000:
                kind = "video" if fp.endswith(".mp4") else "document"
                with open(fp, "rb") as f:
                    requests.post(f"https://api.telegram.org/bot{tok}/send{'Video' if kind == 'video' else 'Document'}",
                                  data={"chat_id": chat, "caption": os.path.basename(fp)},
                                  files={kind: (os.path.basename(fp), f)}, timeout=300)
    except Exception as e:
        log("  engine 2 report not sent to Telegram:", str(e)[:120])


_E2_BN = {"A_rig": "rig", "A_rig_safe_range": "rig (হাত নিরাপদ সীমায়)", "B_complete_pose": "সম্পূর্ণ আঁকা ভঙ্গি",
          "C_static_pose": "স্থির ছবি", "camera": "ক্যামেরা", "MISSING": "নেই"}


def engine_audit_run():
    """mode = engine_audit: what engine 2 has, what is approved, what each MVP action would use (preview and
    production), the rig's safe arm range. Writes work/engine_audit/engine_audit.json."""
    from engine2 import mvp
    out = os.path.join(HERE, "work", "engine_audit")
    os.makedirs(out, exist_ok=True)
    rep = mvp.engine_audit()
    fp = os.path.join(out, "engine_audit.json")
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1, default=str)
    lines = ["🔍 Engine 2 audit - কিছু তৈরি বা প্রকাশ হয়নি। HYBRID_2D_MODE: " + str(rep["flag_HYBRID_2D_MODE"])]
    for cid, c in rep["characters"].items():
        lines.append(f"• {cid}: rig {'আছে' if c['rig'] else 'নেই'}, আঁকা ভঙ্গি {len(c['complete_poses'])}টা, "
                     f"আপনার অনুমোদন: {c['owner_decision'] or 'এখনও নেই'}")
        for d in c.get("decisions_preview") or []:
            lines.append(f"   - {d['action']}: {_E2_BN.get(d['method'], d['method'])}")
    _e2_send(lines, [fp])
    return rep


def asset_qa_run():
    """mode = asset_qa: every complete pose drawing of the character checked against the ORIGINAL reference
    (several identity measurements, one piece, not cut off) + cut-out sheet + 200 % / 400 % close-ups."""
    from engine2 import mvp
    cid = (env("RIG_CHARACTER") or "hari").strip().lower()
    rep = mvp.asset_qa(cid)
    out = os.path.join(HERE, "work", "asset_qa", cid)
    lines = [f"🧪 Engine 2 asset পরীক্ষা: {cid} - কোনো ছবি তৈরি হয়নি, কিছু প্রকাশ হয়নি। পরীক্ষা অনুমোদন নয়।"]
    for pid, r in rep["poses"].items():
        lines.append(f"• {pid}: আগের পরীক্ষা {r['status']}, চেহারা-মিল {r['identity']['verdict']}"
                     + (f" ({'; '.join(r['identity'].get('notes') or [])[:90]})" if r['identity'].get('notes') else ""))
    _e2_send(lines, [os.path.join(out, "cutout_sheet.jpg"), os.path.join(out, "asset_qa_report.json")])
    return rep


def render_test_run():
    """mode = render_test: a 60-second 1280x720 24 fps test video of Hari through the existing scene engine - the
    ten MVP actions chosen by the hybrid decision engine, every frame marked TEST - NOT APPROVED. Missing poses are
    shown neutral and reported, never drawn broken."""
    from engine2 import mvp
    try:                                                   # Rhubarb as in rig_test (mouth timing); else amplitude
        import glob
        import subprocess as sp_
        if not os.environ.get("RHUBARB_BIN"):
            tools = os.path.join(HERE, "work", "tools")
            os.makedirs(tools, exist_ok=True)
            if not glob.glob(os.path.join(tools, "Rhubarb*", "rhubarb")):
                r = requests.get("https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/"
                                 "Rhubarb-Lip-Sync-1.14.0-Linux.zip", timeout=120)
                r.raise_for_status()
                open(os.path.join(tools, "rh.zip"), "wb").write(r.content)
                sp_.run(["unzip", "-q", "-o", os.path.join(tools, "rh.zip"), "-d", tools], check=True)
            found = glob.glob(os.path.join(tools, "Rhubarb*", "rhubarb"))
            if found:
                os.chmod(found[0], 0o755)
                os.environ["RHUBARB_BIN"] = found[0]
    except Exception as e:
        log("  rhubarb not available (amplitude lip-sync used instead):", str(e)[:120])
    cid = (env("RIG_CHARACTER") or "hari").strip().lower()
    rep = mvp.render_test(cid, log=log, preview=env("RENDER_PREVIEW") == "1")
    extra = []
    try:                                                   # the comparison sheets for your eyes
        extra.append(mvp.scale_sheet(cid)[0])
        extra.append(mvp.walk_closeup_sheet(cid))
    except Exception as e:
        log("  comparison sheets skipped:", str(e)[:120])
    q = rep["checks"]["video_qa"]
    ls = rep["checks"].get("lip_sync") or {}
    lines = [f"🎬 Engine 2 render পরীক্ষা: {cid}, ৬০ সেকেন্ড - কোনো ছবি তৈরি হয়নি, কিছু প্রকাশ হয়নি।",
             "ভিডিওতে কোনো লেখা নেই। কিন্তু কোনো ছবিই আপনার অনুমোদিত নয় - ফাইলের নামেই NOT_APPROVED লেখা।",
             f"• ভিডিওর কারিগরি পরীক্ষা: {'✅' if q['pass'] else '❌ ' + '; '.join(q['problems'])}",
             f"• ঠোঁট মেলানো: {'Rhubarb (ভাষা-নিরপেক্ষ, বাংলার নিজস্ব উচ্চারণ নয়)' if 'rhubarb' in str(ls.get('method')).lower() else 'শুধু আওয়াজের জোর দেখে (উচ্চারণ মেলানো নয়)'}",
             "• প্রতিটা কাজ কীভাবে দেখানো হল:"]
    for d in rep["decisions"]:
        lines.append(f"   - {d['action']}: {_E2_BN.get(d['method'], d['method'])}")
    if rep.get("missing_actions"):
        lines.append("• ভিডিওতে রাখা হয়নি (ছবি নেই, আসল ভিডিওতেও বন্ধ): " + ", ".join(rep["missing_actions"]))
    if rep.get("problems"):
        lines.append("• সমস্যা: " + "; ".join(rep["problems"][:4]))
    lines.append("কারিগরি পরীক্ষা শিল্পমানের অনুমোদন নয়। অনুমোদন শুধু আপনি দেবেন।")
    _e2_send(lines, [rep["files"].get("video"), rep["files"].get("contact_sheet"),
                     rep["files"].get("ground_shadow_comparison")] + extra)
    return rep

def library_sync_run():
    """ENGINE 2: the permanent Character Asset Library - brings every existing character asset in (no image is made,
    nothing is overwritten, nothing is approved), checks it technically, writes each manifest, reports to Telegram."""
    from engine2 import library as LIB_
    rep = LIB_.sync(log=log)
    lines = ["📚 চরিত্রের স্থায়ী লাইব্রেরি (engine 2) - কোনো ছবি তৈরি হয়নি, কিছু প্রকাশ হয়নি।"]
    for n, r in rep["characters"].items():
        lines.append(f"• {n} ({r['version']}): {r['validation']}; অনুমোদন: "
                     + ("✅ আপনি অনুমোদন দিয়েছেন" if r["approval"] == "USER_APPROVED" else "এখনো নয়")
                     + f"; ভঙ্গি {len(r['poses'])}/10, অংশ {len(r['parts'])}, বাকি {len(r['missing'])}টা")
    lines.append("অনুমোদন শুধু আপনি দেন: GitHub-এ assets/character_library/APPROVALS.json-এ লিখে।")
    _tg_text("\n".join(lines))
    try:
        push_now([os.path.join(HERE, "assets", "character_library")], "character library")
    except Exception:
        pass
    return rep


def story_test_run():
    """V1.1: the story test (3 scenes from the real voice samples) with the three assistants - Gemini reads the
    lines when the key is there; the video + the Bengali match report go to your Telegram. Nothing is posted."""
    import story_test
    llm = _gem_helper if env("ENGINE_GEMINI") != "0" else None
    rep = story_test.run(llm=llm, log=log)
    tot = rep.get("match_totals", {})
    txt = (f"🎬 গল্প-মিল টেস্ট ({rep['duration']:.0f} সেকেন্ড) - কিছু প্রকাশ হয়নি।\n"
           + "\n".join(f"দৃশ্য {s['id']}: {s['location']} ({s['location_status']}), পড়েছে: {s['action_source']}" for s in rep["scenes"])
           + "\nমিল: " + ", ".join(f"{k} {v}" for k, v in tot.items())
           + f"\nগুণমান: {'✅ সব পাস' if rep.get('all_quality_pass') else '❌ কিছু ফেল - রিপোর্ট দেখুন'}"
           + f"\nরেন্ডার {rep['render_seconds']:.0f} সেকেন্ড ({rep['speed_x_realtime']}x)")
    vid = os.path.join(story_test.OUT, "story_test.mp4")
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    try:
        if tok and chat and os.path.exists(vid) and os.path.getsize(vid) < 48_000_000:
            with open(vid, "rb") as f:
                requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": chat, "caption": txt[:1000]},
                              files={"video": ("story_test.mp4", f, "video/mp4")}, timeout=300)
            md = os.path.join(story_test.OUT, "story_match_report.md")
            if os.path.exists(md):
                with open(md, "rb") as f:
                    requests.post(f"https://api.telegram.org/bot{tok}/sendDocument", data={"chat_id": chat},
                                  files={"document": ("story_match_report.md", f, "text/markdown")}, timeout=120)
        else:
            _tg_text(txt)
    except Exception as e:
        log("  story test not sent to Telegram:", str(e)[:120])
    return rep


def pilot_run():
    """MODE=pilot: the 60-second test of the character pipeline with REAL free Cloudflare characters - nothing is
    posted; the video and its report come to your Telegram and stay 3 days as a GitHub artifact."""
    import pilot
    os.makedirs(CHAR_CACHE, exist_ok=True)
    rep = pilot.run("B", env("ANIM_QUALITY") or "BALANCED", image_fn=_char_image, upload_fn=_char_upload, log=log)
    try:
        push_now([os.path.join(ASSETS, "characters", "index.json")], "character library (pilot)")
    except Exception:
        pass
    vid = os.path.join(pilot.OUT, "pilot.mp4")
    txt = (f"🎬 ৬০ সেকেন্ডের Pilot (আসল চরিত্র) তৈরি - কিছু প্রকাশ হয়নি।\n"
           f"চরিত্র: " + ", ".join(f"{k}={v['mode']}" for k, v in rep["characters"].items()) + "\n"
           f"নতুন ছবি: {rep['library']['images_made']} · ব্যর্থ: {rep['library']['image_fail']} · মুখের মিল: {rep['face_similarity_avg']}\n"
           f"Lip-sync ফ্রেম: {rep['lip_sync_frames']}\n"
           f"রেন্ডার: BALANCED {rep['speed_balanced_x_realtime']}x · FAST {rep['speed_fast_x_realtime']}x বাস্তব সময় "
           f"({rep['cpu_cores']} CPU) · সর্বোচ্চ RAM {rep['peak_ram_mb']} MB\n{rep['zero_cost']}")
    try:
        tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
        if tok and chat and os.path.exists(vid) and os.path.getsize(vid) < 48_000_000:
            with open(vid, "rb") as f:
                requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": chat, "caption": txt[:1000]},
                              files={"video": ("pilot.mp4", f, "video/mp4")}, timeout=300)
            sheet = os.path.join(pilot.OUT, "characters.jpg")
            if os.path.exists(sheet):
                with open(sheet, "rb") as f:
                    requests.post(f"https://api.telegram.org/bot{tok}/sendPhoto", data={"chat_id": chat,
                                  "caption": "চরিত্রগুলোর সব ছবি (Character Library)"},
                                  files={"photo": ("characters.jpg", f, "image/jpeg")}, timeout=120)
        else:
            _tg_text(txt)
    except Exception as e:
        log("  pilot not sent to Telegram:", str(e)[:120])
    return rep


def render_clips(jobs):
    """All scene pictures moved into film clips - several at once (GitHub's machine has several processor cores):
    about 3x faster than one after the other. If the video is running late, the simpler (faster) motion is used."""
    jobs = [j for j in jobs if not (os.path.exists(j[2]) and os.path.getsize(j[2]) >= 1000)]
    if not jobs:
        return
    at = extras.PUBLISH.get("at")
    left = (at - dt.datetime.now(extras.IST)).total_seconds() / 60 if at else 999
    ran = (time.time() - JOB_START) / 60
    full_for = float(env("FULL_MOTION_MINUTES") or 240)   # 23 Nov 2026, the owner: full motion for at least 4 hours
    short = left < 25 + len(jobs) * 0.8 or job_minutes_left() < 40 + len(jobs) * 0.6
    if short and env("SIMPLE_MOTION") != "1":
        if ran >= full_for or job_minutes_left() < 20 + len(jobs) * 0.4:   # (only when GitHub's 6-hour limit is near)
            log(f"  the run has gone {ran / 60:.1f} hours and only {min(left, job_minutes_left()):.0f} minutes are left - "
                "simpler picture motion now")
            os.environ["SIMPLE_MOTION"] = "1"
        else:
            log(f"  {left:.0f} minutes to the publish time, but the run has gone only {ran / 60:.1f} hours - full motion "
                f"anyway (the owner's rule: no simple motion before {full_for / 60:.0f} hours)")
    workers = max(1, min(int(env("CLIP_WORKERS") or 4), os.cpu_count() or 2))
    t0 = time.time()
    if workers > 1 and len(jobs) > 1:
        try:
            import multiprocessing as mp
            from concurrent.futures import ProcessPoolExecutor
            pool = ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("fork"))
            futs = [pool.submit(_clip_job, j) for j in jobs]
            for k, f in enumerate(futs):
                f.result(timeout=900)                 # one clip never takes 15 minutes - if it does, it is stuck
                if (k + 1) % 5 == 0 or k + 1 == len(jobs):
                    log(f"  clips: {k + 1}/{len(jobs)} ({(time.time() - t0) / 60:.1f} min, {workers} at once)")
            pool.shutdown(wait=True)
            return
        except Exception as e:
            log("  parallel clips failed - the rest one by one with simple motion:", str(e)[:150] or type(e).__name__)
            try:
                for pr in list(getattr(pool, "_processes", {}).values()):
                    pr.kill()
                pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            os.environ["SIMPLE_MOTION"] = "1"
    for k, job in enumerate(jobs):
        if not os.path.exists(job[2]) or os.path.getsize(job[2]) < 1000:
            scene_clip(*job)
        log(f"  clip {k + 1}/{len(jobs)}")


def build_video(scene_parts, lang, out):
    """scene_parts: list of dict(image, lines, sounds, mood). Returns mp4 path."""
    global TIMELINE
    clips, segs, t, wavs, part_times, jobs = [], [], 0.0, [], [], []
    voices = scene_parts[0]["voices"]
    try:                                             # 24 Nov 2026: no English stage direction is ever spoken
        from tvtoon import textclean as _TC
        n_ = sum(_TC.clean_story({"scenes": [{"lines": sp.get("lines") or []}]}) for sp in scene_parts)
        if n_:
            log(f"  {n_} line(s): an English stage direction was taken out of the spoken words (kept as the action)")
    except Exception as e_:
        log("  English check skipped:", str(e_)[:100])
    prepare_gemini_voices(scene_parts, voices, lang)       # all lines (intro + story + ending) or none
    extras.parler_unload()                           # (frees ~4 GB before the video is put together)
    NARR_TEMPO[0] = 1.0
    NARR_WAVS.clear()
    if _VSP and env("VOICE_STYLE") != "0" and VOICE_CONTEXT[0] == "main":
        try:                                         # 24 Nov 2026: the narrator at the reference presenter's speed
            import voice_style as _VS3
            nar_ = [GEMINI_CACHE[(i, j)] for i, sp in enumerate(scene_parts) for j, ln in enumerate(sp.get("lines") or [])
                    if (i, j) in GEMINI_CACHE and str(ln.get("speaker", "narrator")).lower().startswith("narrat")]
            NARR_TEMPO[0] = _VS3.tempo_for(nar_[:60])
            if NARR_TEMPO[0] != 1.0:
                log(f"  narrator speed set to the reference style: x{NARR_TEMPO[0]:.2f} (the pitch stays)")
        except Exception as e_:
            log("  narrator speed check skipped:", str(e_)[:100])
    for i, sp in enumerate(scene_parts):
        log(f"Voices + sound {i + 1}/{len(scene_parts)}" + extras.machine_room())
        part_times.append(t)
        a = os.path.join(WORK, f"audio_{i:02d}.wav")
        wavs.append(a)
        d, subs = make_scene_audio(sp["lines"], voices, lang, i, sp.get("sounds"), sp.get("mood", "creepy"), a,
                                   sp.get("ambience"), sp.get("place", ""))
        c = os.path.join(WORK, f"clip_{i:02d}.mp4")
        shots = sp.get("shots") or []
        segments = []
        for k, (st, du, nar, tx) in enumerate(subs):        # picture changes when the next line starts
            img = shots[k] if k < len(shots) and shots[k] else sp["image"]
            segments.append((img, 0.0 if k == 0 else max(0.0, st - 0.2)))
        if not segments:
            segments = [(sp["image"], 0.0)]
        spoken = [ln for ln in sp["lines"] if str(ln.get("text", "")).strip()]
        talk = [(st, st + du, nar, (spoken[k].get("emotion", "") if k < len(spoken) else ""), tx)
                for k, (st, du, nar, tx) in enumerate(subs)]
        comp_ = None
        if sp.get("comp"):                           # V8 character mode: the written plan of this scene
            try:
                import manifest as _mf
                spk_ = [(None if str(ln.get("speaker", "")).lower().startswith("narrat") else ln.get("speaker"))
                        for ln in spoken]
                beats_ = [(st, st + du, spk_[k] if k < len(spk_) else None,
                           (spoken[k].get("emotion", "") if k < len(spoken) else ""), tx)
                          for k, (st, du, nar, tx) in enumerate(subs)]
                m_ = _mf.build_scene(i, sp["comp"]["scene"], beats_, duration(a), sp["comp"]["by_name"],
                                     sp["comp"]["bg"], sp.get("mood"), props=sp["comp"].get("props"))
                MANIFESTS.append(m_)
                comp_ = {"manifest": m_, "records": sp["comp"]["records"]}
            except Exception as e:
                log(f"  scene manifest {i} failed - classic motion for this scene:", str(e)[:150])
        if sp.get("engine") and not comp_:           # V1.1 ANIM_MODE=cartoon: the story's own lines, exactly timed
            spk_ = [(None if str(ln.get("speaker", "")).lower().startswith("narrat") else ln.get("speaker")) for ln in spoken]
            beats_ = [(st, st + du, spk_[k] if k < len(spk_) else None,
                       (spoken[k].get("emotion", "") if k < len(spoken) else ""), tx) for k, (st, du, nar, tx) in enumerate(subs)]
            comp_ = {"engine": {"scene": {"place": sp.get("place", "")}, "beats": beats_, "chars": sp["engine"]["chars"],
                                "designs": sp["engine"].get("designs") or {}}}
        if sp.get("cartoon25d") and not comp_:
            _c25 = dict(sp["cartoon25d"])
            _c25["actions"] = [str(ln.get("action") or ln.get("en") or "") for ln in spoken]
            _c25["speakers"] = [str(ln.get("speaker") or "") for ln in spoken]
            _c25["revealed"] = [bool(ln.get("_revealed", False)) for ln in spoken]
            comp_ = {"cartoon25d": _c25}
        tv_done = False
        if sp.get("tvtoon") is not None and not comp_:   # 23 Nov 2026: the TV cartoon, on the bot's own lines
            try:
                from tvtoon import bot as tvbot
                j_ok = [j for j, ln in enumerate(sp["lines"]) if str(ln.get("text", "")).strip()]
                lw_ = [os.path.join(WORK, f"v_{i:02d}_{j:02d}.wav") for j in j_ok]
                spec_ = tvbot.part_spec(tvbot._STATE["ep"], sp["tvtoon"], spoken, subs, lw_, duration(a), W, H, FPS)
                tvbot.render_part(spec_, a, c, W, H, FPS, SR, WORK, log)
                tv_done = os.path.exists(c) and os.path.getsize(c) >= 1000
                log(f"  cartoon scene {i + 1}: {spec_['location']}, {len(spec_['cast'])} people")
                qc_ = STATE.setdefault("tvtoon_qc", {"scenes": [], "failed": []})
                qc_["scenes"].append({"part": i + 1, "location": spec_["location"], "people": [c_["id"] for c_ in spec_["cast"]],
                                      "story_actions": sum(1 for b_ in spec_["beats"] if b_.get("from_story")),
                                      "spoken_lines": sum(1 for b_ in spec_["beats"] if "say" in b_)})
            except Exception as e:
                log(f"  cartoon scene {i + 1} failed ({str(e)[:160]}) - this scene is made the classic way")
                STATE.setdefault("tvtoon_qc", {"scenes": [], "failed": []})["failed"].append({"part": i + 1, "error": str(e)[:200]})
                if os.path.exists(c):
                    os.remove(c)
        if not tv_done:
            jobs.append((segments, a, c, i, sp.get("mood", "creepy"), talk, comp_))
        segs += [(t + s, du, nar, tx) for s, du, nar, tx in subs]
        clips.append(c)
        t += duration(a)
    if any(len(jb) >= 7 and isinstance(jb[6], dict) and jb[6].get("cartoon25d") for jb in jobs):
        try:
            cutout_session()
        except Exception:
            pass
    render_clips(jobs)
    try:                                             # V1.1: what the three assistants did, for the team report
        import story_engine
        rows_, md_ = story_engine.summary(WORK)
        if rows_:
            STATE["engine_rows"] = rows_
            with open(os.path.join(WORK, "story_match_report.md"), "w", encoding="utf-8") as f_:
                f_.write(md_)
    except Exception as e:
        log("  cartoon match report skipped:", str(e)[:120])
    if MANIFESTS:
        try:
            import manifest as _mf
            _mf.save(MANIFESTS, os.path.join(WORK, "scene_manifest.json"))
        except Exception:
            pass
    lst = os.path.join(WORK, "clips.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(c)}'\n" for c in clips)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(WORK, "joined.mp4")])
    alst = os.path.join(WORK, "audio.txt")
    with open(alst, "w") as f:
        f.writelines(f"file '{os.path.basename(a)}'\n" for a in wavs)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", alst, "-c", "pcm_s16le", os.path.join(WORK, "full.wav")])
    extras.normalize_loudness(os.path.join(WORK, "full.wav"))    # as loud as big channels, quiet parts kept
    write_ass(segs, os.path.join(WORK, "subs.ass"), LANGS[lang]["font_family"])
    vf = f"ass=subs.ass:fontsdir={os.path.dirname(FONT)}:shaping=complex,tpad=stop_mode=clone:stop_duration=3"
    total = duration(os.path.join(WORK, "full.wav"))
    TIMELINE = (part_times, segs)
    try:                                   # small "Like - Share - Follow" pill, top right, at the start and the end
        extras.make_badge(FONT, LANGS[lang]["badge"], os.path.join(WORK, "badge.png"), BADGE_COLORS)
        extras.headphone_hint(FONT, LANGS[lang]["hp"], os.path.join(WORK, "hp.png"))
        hook_png(HOOK_TEXT[0], os.path.join(WORK, "hook.png"))
        try:                                         # v70: the heartbeat line (top left), faster in the dark scenes
            METERS[:] = fear_meter(part_times, [sp.get("mood", "creepy") for sp in scene_parts], total)
        except Exception as e:
            METERS[:] = []
            log("  fear meter skipped:", str(e)[:120])
        m_in, m_fc, m_lab = _meter_args(METERS, 5, "h", 24, 20)
        pic = ["-i", "badge.png", "-i", "hp.png", "-i", "hook.png"] + m_in + ["-filter_complex",
               f"[0:v]{vf}[b];[b][2:v]overlay=W-w-24:22:enable='{extras.badge_filter(total)}'[c];"
               f"[c][3:v]overlay=(W-w)/2:H-h-110:enable='between(t,0.5,7)'[d];"
               f"[d][4:v]overlay=0:0:enable='between(t,0,4.5)'[h]" + m_fc, "-map", f"[{m_lab}]"]
    except Exception as e:
        log("  badge skipped:", str(e)[:120])
        pic = ["-vf", vf, "-map", "0:v"]
    r = subprocess.run(["ffmpeg", "-y", "-i", "joined.mp4", "-i", "full.wav"] + pic + ["-map", "1:a",
                        "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "veryfast" if total > 900 else "medium",
                        "-crf", "23", "-maxrate", "3500k", "-bufsize", "7000k", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart",
                        os.path.abspath(out)], capture_output=True, text=True, cwd=WORK)
    if r.returncode != 0:
        raise RuntimeError("final render failed:\n" + r.stderr[-2000:])
    PORTRAIT[0] = None
    if env("FB_PORTRAIT") != "0":
        try:
            PORTRAIT[0] = make_portrait(segs, lang, total)
        except Exception as e:
            log("  9:16 version failed - Facebook gets the normal one:", str(e)[:200])
    return out


def next_card(text, bg):
    """16:9 card for the 'next story' preview: the title big on a dark picture"""
    try:
        from PIL import ImageEnhance, ImageFilter
        img = Image.open(bg).convert("RGB").resize((W, H)) if bg and os.path.exists(bg) else Image.new("RGB", (W, H))
        img = ImageEnhance.Brightness(img.filter(ImageFilter.GaussianBlur(6))).enhance(0.3)
        d = ImageDraw.Draw(img)
        mt = re.search(r"['‘’\"]([^'‘’\"]{2,60})['‘’\"]", text)
        head = text.split("...")[0].strip(" .।") + "..."
        lines = [(head, 46, (255, 255, 255)), ((mt.group(1) if mt else ""), 78, (255, 215, 0))]
        y = H // 2 - 110
        for t_, size, col in lines:
            if not t_:
                continue
            rows, f, sz = extras._fit_text(d, extras.no_tofu(t_), FONT, W - 120, size, lines_max=2)
            for r_ in rows:
                tw = d.textlength(r_, font=f)
                d.text(((W - tw) / 2, y), r_, font=f, fill=col, stroke_width=max(3, sz // 14), stroke_fill=(0, 0, 0))
                y += int(sz * 1.3)
            y += 20
        out = os.path.join(WORK, "next_card.jpg")
        img.save(out, quality=92)
        return out
    except Exception as e:
        log("  next-story card skipped:", str(e)[:120])
        return None


def top_png(path, show, title):
    """the show and the story's title at the top of the 9:16 video"""
    VW, VH = 720, 1280
    img = Image.new("RGBA", (VW, 290), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = 40
    for text, size, col in ((show, 40, (230, 230, 230, 255)), (title, 54, (255, 215, 0, 255))):
        if not text:
            continue
        rows, f, sz = extras._fit_text(d, extras.no_tofu(text), FONT, VW - 70, size, lines_max=1 if text == show else 2)
        for r_ in rows:
            tw = d.textlength(r_, font=f)
            d.text(((VW - tw) / 2, y), r_, font=f, fill=col, stroke_width=max(3, sz // 14), stroke_fill=(0, 0, 0, 255))
            y += int(sz * 1.3)
        y += 12
    img.save(path)
    return path


# ===================== v70: the fear meter - a heartbeat line that runs faster as the story gets more frightening
METER = {"calm": (72, (90, 235, 130)), "sad": (72, (90, 235, 130)), "creepy": (92, (255, 215, 60)),
         "tense": (116, (255, 140, 40)), "scare": (142, (255, 50, 50)), "scary": (142, (255, 50, 50))}


def _ecg(ph):
    """one heartbeat (ph 0..1): a small wave, the sharp spike, a round wave"""
    g = lambda c, w, a: a * math.exp(-((ph - c) / w) ** 2)
    return g(0.18, 0.035, 0.12) - g(0.335, 0.012, 0.18) + g(0.36, 0.014, 1.0) - g(0.39, 0.014, 0.28) + g(0.6, 0.06, 0.22)


def fear_meter(part_times, moods, total, start=6.0):
    """Small looping heartbeat films (one per mood that occurs) + when each is shown: [(file, enable-expression)].
    The line, the little heart and the number beat faster and turn from green to red as the scenes get darker."""
    if env("FEAR_METER") != "1" or not part_times:      # (owner's audit, 24 Nov 2026: the heartbeat overlay is not
        return []                                       #  part of the story - OFF; the repo variable FEAR_METER=1 brings it back)
    mw, mh = 300, 80
    ends = list(part_times[1:]) + [total]
    spans = {}
    for st, en, mood in zip(part_times, ends, moods):
        bpm = METER.get(str(mood).lower(), METER["creepy"])[0]
        st = max(st, start)
        if en - st > 0.5:
            spans.setdefault(bpm, []).append((st, en))
    out = []
    digits = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
    for bpm, sp in sorted(spans.items()):
        col = next(c for b, c in METER.values() if b == bpm)
        beat = 60.0 / bpm
        beats = max(2, round(3.2 / beat))
        frames = max(8, round(beats * beat * FPS))
        d_ = os.path.join(WORK, f"meter_{bpm}")
        os.makedirs(d_, exist_ok=True)
        try:
            f_num = extras._font(FONT, 34)
        except Exception:
            f_num = None
        for k in range(frames):
            now = k / frames * beats                  # in beats
            img = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([0, 0, mw - 1, mh - 1], radius=18, fill=(8, 8, 12, 150))
            x0, x1, mid = 70, mw - 78, mh // 2 + 10
            pts = []
            for x in range(x0, x1):                   # the newest moment is at the right end
                ph = (now - (x1 - x) / (x1 - x0) * 2.4) % 1.0
                pts.append((x, mid - _ecg(ph) * 34))
            d.line(pts, fill=col + (255,), width=3, joint="curve")
            d.ellipse([x1 - 4, pts[-1][1] - 4, x1 + 4, pts[-1][1] + 4], fill=(255, 255, 255, 255))
            pulse = 1.0 + 0.28 * max(0.0, _ecg(now % 1.0))            # the heart swells on every beat
            r = 12 * pulse
            cx, cy = 36, mh // 2 - 2
            d.ellipse([cx - r * 1.05, cy - r, cx, cy + r * 0.2], fill=col + (255,))
            d.ellipse([cx, cy - r, cx + r * 1.05, cy + r * 0.2], fill=col + (255,))
            d.polygon([(cx - r * 1.02, cy - r * 0.25), (cx + r * 1.02, cy - r * 0.25), (cx, cy + r * 1.25)],
                      fill=col + (255,))
            if f_num:
                num = str(bpm).translate(digits) if FONT and "Bengali" in os.path.basename(FONT) else str(bpm)
                try:
                    d.text((x1 + 10, mh // 2 - 26), extras.fit_glyphs(num, FONT), font=f_num, fill=(255, 255, 255, 235))
                except Exception:
                    pass
            img.save(os.path.join(d_, f"f_{k:03d}.png"))
        mov = os.path.join(WORK, f"meter_{bpm}.mov")
        run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(d_, "f_%03d.png"),
             "-c:v", "qtrle", "-pix_fmt", "argb", mov])
        shutil.rmtree(d_, ignore_errors=True)
        merged = []
        for st, en in sp:                             # neighbouring scenes of one mood = one stretch
            if merged and st - merged[-1][1] < 0.05:
                merged[-1][1] = en
            else:
                merged.append([st, en])
        out.append((os.path.basename(mov), "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in merged)))
    return out


def _meter_args(meters, first_index, last_label, x, y):
    """ffmpeg inputs + filter steps that lay the heartbeat films over [last_label]; returns (inputs, filter, label)"""
    inp, fc, lab = [], "", last_label
    for k, (mov, when) in enumerate(meters):
        inp += ["-stream_loop", "-1", "-i", mov]
        fc += f";[{lab}][{first_index + k}:v]overlay={x}:{y}:enable='{when}'[mt{k}]"
        lab = f"mt{k}"
    return inp, fc, lab


def make_portrait(segs, lang, total):
    """Facebook: the same film in 9:16 - the picture big in the middle (gently panning, so nothing stays hidden),
    a dark blurred copy behind it, the show + title at the top and big subtitles (with the speaker's name) below."""
    VW, VH, FHh, FY = 720, 1280, 560, 300
    fw = int(FHh * 16 / 9) // 2 * 2
    write_ass(segs, os.path.join(WORK, "subs_v.ass"), LANGS[lang]["font_family"], size=(VW, VH), fs=(44, 46),
              margin_v=150, max_len=30)
    show, title = STATE.get("top_text") or ("", "")
    top_png(os.path.join(WORK, "top_v.png"), show, title)
    fc = (f"[0:v]split[a][b];[a]scale=180:320:force_original_aspect_ratio=increase,crop=180:320,boxblur=8:2,"
          f"scale={VW}:{VH},eq=brightness=-0.28[bg];"
          f"[b]scale={fw}:{FHh},crop={VW}:{FHh}:'({fw}-{VW})/2+({fw}-{VW})*0.45*sin(2*PI*t/18)':0[fg];"
          f"[bg][fg]overlay=0:{FY}[m];[m][2:v]overlay=0:0[t];"
          f"[t]ass=subs_v.ass:fontsdir={os.path.dirname(FONT)}:shaping=complex[s]")
    m_in, m_fc, m_lab = _meter_args(METERS, 3, "s", 20, FY + 14)       # v70: the heartbeat line on the picture
    fc += m_fc + f";[{m_lab}]format=yuv420p[v]"
    out_v = os.path.join(WORK, "facebook_9x16.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-i", "joined.mp4", "-i", "full.wav", "-i", "top_v.png"] + m_in + ["-filter_complex", fc,
                        "-map", "[v]", "-map", "1:a", "-t", f"{total:.2f}", "-r", str(FPS), "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                        "-movflags", "+faststart", out_v], capture_output=True, text=True, cwd=WORK)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    log("  Facebook: 9:16 version made")
    return out_v


def portrait_thumb(thumb):
    """9:16 thumbnail: the whole poster in the middle, a blurred copy behind"""
    from PIL import ImageEnhance, ImageFilter
    VW, VH = 1080, 1920
    own = os.path.join(WORK, "thumbnail_portrait.jpg")
    if os.path.exists(own):                          # the poster made for phones (words on top, ghost below)
        return own
    t = Image.open(thumb).convert("RGB")
    s = max(VW / t.width, VH / t.height)
    bg = t.resize((int(t.width * s) + 1, int(t.height * s) + 1))
    bg = bg.crop(((bg.width - VW) // 2, (bg.height - VH) // 2, (bg.width - VW) // 2 + VW, (bg.height - VH) // 2 + VH))
    bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(30))).enhance(0.6)
    fg = t.resize((VW, VW * t.height // t.width))
    bg.paste(fg, (0, (VH - fg.height) // 2))
    out = os.path.join(WORK, "thumbnail_9x16.jpg")
    bg.save(out, quality=93)
    return out


# ----------------------------------------------------------------- 7. posting
def _fb_json(r):
    try:
        return r.json()
    except Exception:
        raise RuntimeError(f"Facebook replied HTTP {r.status_code}: {r.text[:200]!r}")


def fb_when():
    at = extras.publish_time()
    if at:
        log(f"  Facebook: scheduled for {at.strftime('%H:%M')} India time")
        return {"published": "false", "scheduled_publish_time": str(int(at.timestamp()))}
    return {"published": "true"}


def post_to_facebook(video, thumb, title, description):
    """Uploads in pieces (resumable), so big videos don't fail half-way."""
    if PORTRAIT[0] and os.path.exists(PORTRAIT[0]):           # 9:16 - fills the whole phone screen
        video = PORTRAIT[0]
        try:
            thumb = portrait_thumb(thumb) if thumb and os.path.exists(thumb) else thumb
        except Exception as e:
            log("  9:16 thumbnail skipped:", str(e)[:120])
    else:
        video, thumb = extras.fb_square(video, thumb, WORK)   # 1:1 ranks better on phones
    if not dest_on("facebook"):
        raise RuntimeError("Facebook is switched off on Telegram (/facebook_on to switch it on)")
    description = extras.fb_caption(description)               # Facebook likes 10-400 characters
    page, token = need_env("FB_PAGE_ID"), need_env("FB_PAGE_TOKEN")
    url = f"https://graph-video.facebook.com/v21.0/{page}/videos"
    size = os.path.getsize(video)
    log(f"  video size: {size / 1e6:.0f} MB")
    for attempt in range(3):
        try:
            js = _fb_json(requests.post(url, data={"access_token": token, "upload_phase": "start",
                                                   "file_size": str(size)}, timeout=120))
            if "error" in js:
                err = js["error"]
                if err.get("code") in (190, 200, 10, 100):
                    raise PermissionError(f"Facebook refused: {err.get('message')} -> check FB_PAGE_ID / FB_PAGE_TOKEN")
                raise RuntimeError(err.get("message"))
            sid, start, end = js["upload_session_id"], int(js["start_offset"]), int(js["end_offset"])
            with open(video, "rb") as f:
                while start < end:
                    f.seek(start)
                    chunk = f.read(end - start)
                    for t in range(4):
                        try:
                            jr = _fb_json(requests.post(url, data={"access_token": token, "upload_phase": "transfer",
                                                                   "upload_session_id": sid, "start_offset": str(start)},
                                                        files={"video_file_chunk": ("chunk", chunk, "application/octet-stream")},
                                                        timeout=600))
                            if "error" in jr:
                                raise RuntimeError(jr["error"].get("message"))
                            break
                        except Exception as e:
                            if t == 3:
                                raise
                            log(f"    piece retry: {str(e)[:120]}")
                            time.sleep(10)
                    start, end = int(jr["start_offset"]), int(jr["end_offset"])
                    log(f"    uploaded {start / 1e6:.0f}/{size / 1e6:.0f} MB")
            with open(thumb, "rb") as th:
                jf = _fb_json(requests.post(url, data={"access_token": token, "upload_phase": "finish",
                                                       "upload_session_id": sid, "title": title,
                                                       "description": description, **fb_when()},
                                            files={"thumb": ("thumb.jpg", th, "image/jpeg")}, timeout=300))
            if jf.get("success") or jf.get("id"):
                extras.feed_note("video", extras.PUBLISH.get("at"))
                return js.get("video_id") or jf.get("id") or sid
            raise RuntimeError(str(jf)[:300])
        except PermissionError:
            raise
        except Exception as e:
            log(f"  Facebook upload attempt {attempt + 1} failed: {str(e)[:250]}")
            time.sleep(30)
    raise RuntimeError("Facebook upload failed 3 times")


def dest_on(name):
    """V8: is this destination switched on from Telegram (/youtube_off, /facebook_off, /podcast_off,
    /autopublish_off)? Default: on - exactly as before V8."""
    try:
        import control
        return control.dest_on(name, HERE)
    except Exception:
        return True


def youtube_ready():
    return all(env(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")) and dest_on("youtube")


def post_to_youtube(video, thumb, title, description, tags, lang, localizations=None):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": env("YT_CLIENT_ID"), "client_secret": env("YT_CLIENT_SECRET"),
        "refresh_token": env("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"}, timeout=60)
    if not r.ok:
        raise PermissionError("YouTube login failed (check YT_ secrets): " + r.text[:300])
    hdr = {"Authorization": f"Bearer {r.json()['access_token']}"}
    meta = {
        "snippet": {"title": title[:100], "description": description[:4900],
                    "tags": [t.lstrip("#") for t in tags][:15], "categoryId": "24",
                    "defaultLanguage": lang, "defaultAudioLanguage": lang},
        "status": {"privacyStatus": env("YT_PRIVACY") or "public", "selfDeclaredMadeForKids": False,
                   # v112: honest 'altered or synthetic content' label (AI voices and pictures) - YouTube asks for it
                   "containsSyntheticMedia": env("YT_SYNTHETIC") != "0"},   # (V8: the duplicate key removed)
    }
    at = extras.publish_time()
    if at and not env("YT_PRIVACY"):                  # private until the planned time, then public by itself
        meta["status"]["privacyStatus"] = "private"
        meta["status"]["publishAt"] = at.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        log(f"  YouTube: scheduled for {at.strftime('%H:%M')} India time")
    size = os.path.getsize(video)
    if localizations:                                 # the title and summary in English / Hindi too (search reach)
        meta["localizations"] = localizations
    for attempt in range(2):
        parts = "snippet,status" + (",localizations" if meta.get("localizations") else "")
        r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=" + parts,
                          headers={**hdr, "Content-Type": "application/json; charset=UTF-8",
                                   "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
                          data=json.dumps(meta), timeout=60)
        if r.ok or not meta.get("localizations"):
            break
        log("  YouTube did not take the translated titles - uploading without them:", r.text[:150])
        meta.pop("localizations", None)
    if not r.ok:
        raise RuntimeError("YouTube start failed: " + r.text[:400])
    with open(video, "rb") as f:
        up = requests.put(r.headers["Location"], headers={**hdr, "Content-Type": "video/mp4"}, data=f, timeout=1800)
    if not up.ok:
        raise RuntimeError("YouTube upload failed: " + up.text[:400])
    vid = up.json()["id"]
    if not thumb:
        return vid
    try:
        with open(thumb, "rb") as f:
            t = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                              headers={**hdr, "Content-Type": "image/jpeg"}, data=f, timeout=120)
        if not t.ok:
            log("  YouTube thumbnail not set (channel may need phone verification):", t.text[:150])
    except Exception as e:
        log("  YouTube thumbnail error:", e)
    return vid


# ----------------------------------------------------------------- voice demo
DEMO_LINES = {
    "hi": {"narrator": "मैं इस कहानी का सूत्रधार हूँ।", "man": "मैं एक आदमी हूँ, मेरी आवाज़ ऐसी है।",
           "woman": "मैं एक औरत हूँ, मेरी आवाज़ ऐसी है।", "young man": "मैं एक नौजवान लड़का हूँ।",
           "young woman": "मैं एक नौजवान लड़की हूँ।", "old man": "मैं एक बूढ़ा आदमी हूँ।",
           "old woman": "मैं एक बूढ़ी औरत हूँ।", "boy": "मैं एक छोटा बच्चा हूँ।", "girl": "मैं एक छोटी बच्ची हूँ।",
           "ghost": "मैं... इस हवेली की आत्मा हूँ..."},
    "bn": {"narrator": "আমি এই গল্পের কথক।", "man": "আমি একজন পুরুষ, আমার গলা এরকম।",
           "woman": "আমি একজন মহিলা, আমার গলা এরকম।", "young man": "আমি একজন যুবক।",
           "young woman": "আমি একজন যুবতী।", "old man": "আমি একজন বুড়ো মানুষ।", "old woman": "আমি একজন বুড়ি।",
           "boy": "আমি একটা ছোট ছেলে।", "girl": "আমি একটা ছোট মেয়ে।", "ghost": "আমি... এই বাড়ির আত্মা..."},
}
DEMO_CAST = [("man", "male", "adult", "human"), ("woman", "female", "adult", "human"),
             ("young man", "male", "young", "human"), ("young woman", "female", "young", "human"),
             ("old man", "male", "old", "human"), ("old woman", "female", "old", "human"),
             ("boy", "male", "child", "human"), ("girl", "female", "child", "human"),
             ("ghost", "female", "old", "ghost")]


def voice_demo():
    """Makes work/voice_demo_hi.mp3 and work/voice_demo_bn.mp3 - every voice type says one line."""
    np = _np()
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    for lang in ("hi", "bn"):
        cast = Cast({"characters": [{"name": n, "gender": g, "age": a, "kind": k, "look": ""}
                                    for n, g, a, k in DEMO_CAST]})
        voices = Voices(lang, cast)
        lines = [{"speaker": "narrator", "text": DEMO_LINES[lang]["narrator"]}]
        lines += [{"speaker": n, "text": DEMO_LINES[lang][n]} for n, *_ in DEMO_CAST]
        out = os.path.join(WORK, f"voice_demo_{lang}.wav")
        make_scene_audio(lines, voices, lang, 0, ["wind"], "creepy", out)
        run(["ffmpeg", "-y", "-i", out, "-b:a", "160k", out.replace(".wav", ".mp3")])
        for n, *_ in DEMO_CAST:
            log(f"  {lang} {n:12s} -> {voices.map[n.lower()]}")
    log("Voice demo ready: download 'horror-video' from this run's page (Artifacts).")


# ----------------------------------------------------------------- main
PLANS_FILE = os.path.join(HERE, "assets", "today_scripts.json")    # stories written in the morning
TEASERS_FILE = os.path.join(HERE, "assets", "teasers.json")       # which morning teasers are out


def _jload(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _jsave(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


GIT_ME = ["-c", "user.name=story-bot", "-c", "user.email=story-bot@users.noreply.github.com"]


def _git(*args, timeout=300):
    """git, ALWAYS with the bot's name. 9 Nov 2026: new files had been uploaded to GitHub during the 8 PM run, so
    'git pull --rebase' had to make a new commit - but GitHub's computer has no git name, the save stopped half-way
    ('You are not currently on a branch') and every later save of the night failed: the history entry and the
    series memory (part 2 on Thursday) were lost although the video was posted."""
    return subprocess.run(["git"] + GIT_ME + [str(a) for a in args], cwd=HERE, capture_output=True, text=True,
                          timeout=timeout)


def _git_note(r):
    lines = [x.strip() for x in ((r.stderr or "") + "\n" + (r.stdout or "")).splitlines()
             if x.strip() and not x.startswith(("hint:", " ", "\t"))]
    return (lines[-1] if lines else f"git exit {r.returncode}")[:160]


def _git_branch():
    r = _git("symbolic-ref", "-q", "--short", "HEAD")
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else (env("GITHUB_REF_NAME") or "main")


def git_unstick(keep_files=True):
    """A save that stopped half-way is put right, so the bot is never left 'not on a branch' for the rest of the run.
    keep_files=False: straight after a failed pull (nothing was written since) - it is undone exactly.
    keep_files=True: files may have been written since - every file stays as it is now (the newest), then what
    waited in the stash, then the saves that had not reached GitHub yet. Returns True when something was put right."""
    gd = os.path.join(HERE, ".git")
    rebasing = [d for d in ("rebase-merge", "rebase-apply") if os.path.isdir(os.path.join(gd, d))]
    merging = os.path.exists(os.path.join(gd, "MERGE_HEAD"))
    if not rebasing and not merging and _git("symbolic-ref", "-q", "HEAD").returncode == 0:
        return False
    br = env("GITHUB_REF_NAME") or "main"
    if not keep_files:
        if rebasing and _git("rebase", "--abort").returncode == 0:
            rebasing = []
        if merging and _git("merge", "--abort").returncode == 0:
            merging = False
    if rebasing or merging or _git("symbolic-ref", "-q", "HEAD").returncode != 0:
        oh = ""
        for d in rebasing:
            try:
                with open(os.path.join(gd, d, "orig-head")) as f:
                    oh = f.read().strip() or oh
            except OSError:
                pass
        _git("rebase", "--quit")
        _git("merge", "--quit")
        _git("checkout", "-B", br)
        _git("branch", f"--set-upstream-to=origin/{br}")
        _git("reset", "-q")
        same = lambda f: _git("diff", "--quiet", "HEAD", "--", f).returncode == 0
        for f in _git("diff", "--name-only").stdout.split():
            try:
                with open(os.path.join(HERE, f), encoding="utf-8", errors="ignore") as fh:
                    if any(ln.startswith("<<<<<<< ") for ln in fh):
                        _git("checkout", "--", f)
            except OSError:
                pass
        if _git("rev-parse", "-q", "--verify", "refs/stash").returncode == 0:
            for f in _git("stash", "show", "--name-only", "stash@{0}").stdout.split():
                if same(f):
                    _git("checkout", "stash@{0}", "--", f)
        mb = _git("merge-base", "HEAD", oh).stdout.strip() if oh else ""
        for f in (_git("diff", "--name-only", mb, oh).stdout.split() if mb else []):
            if same(f):
                _git("checkout", oh, "--", f)
            _git("add", "-A", "-f", "--", f)         # these were saved already: they go with this save again
    log("  git: a save that had stopped half-way was put right (nothing lost)")
    return True


def _git_ahead():
    r = _git("rev-list", "--count", f"origin/{_git_branch()}..HEAD")
    return r.returncode == 0 and r.stdout.strip() not in ("", "0")


def git_sync(tries=3):
    """Sends this run's saved commits to GitHub - first taking in whatever else changed there meanwhile (your own
    uploads during the run). Never stops half-way. Returns (ok, reason)."""
    note = ""
    for k in range(tries):
        br = _git_branch()
        try:
            r = _git("pull", "--rebase", "--autostash", "-q", "origin", br)
            if r.returncode != 0:                    # could not put our commits on top: undo, then MERGE instead
                note = _git_note(r)
                git_unstick(keep_files=False)
                r = _git("pull", "--no-rebase", "--no-edit", "--autostash", "-X", "ours", "-q", "origin", br)
                if r.returncode != 0:
                    note = _git_note(r)
                    git_unstick(keep_files=False)
                    time.sleep(5 * (k + 1))
                    continue
            p = _git("push", "-q", "origin", f"HEAD:{br}")
        except subprocess.TimeoutExpired:
            note = "GitHub did not answer in time"
            lock = os.path.join(HERE, ".git", "index.lock")
            if os.path.exists(lock):                 # (left behind by the stopped git)
                os.remove(lock)
            git_unstick(keep_files=False)
            continue
        if p.returncode == 0:
            return True, ""
        note = _git_note(p)
        time.sleep(5 * (k + 1))
    return False, note


def push_now(paths, why):
    """Saves files to GitHub RIGHT AWAY (not only at the end of the run), so the later runs surely find them -
    e.g. this morning's stories for the afternoon and night videos."""
    if MOCK or DRY_RUN or env("GITHUB_ACTIONS") != "true":
        return
    try:
        git_unstick()
        subprocess.run(["git", "add", "-f"] + [p for p in paths if os.path.exists(p)], cwd=HERE, check=True,
                       capture_output=True)
        c = _git("commit", "-q", "-m", why)
        if c.returncode != 0 and not _git_ahead():
            return                                   # nothing new to save
        ok, note = git_sync()
        log("  saved to GitHub:", why if ok else f"NOT yet - {note} (it goes with the next save)")
    except Exception as e:
        log("  could not save to GitHub now:", str(e)[:150])


def load_plan(slot):
    """The story the morning run already wrote for this time slot (and promised in its teaser)."""
    if not slot or env("USE_MORNING_SCRIPT") == "0":
        return None
    p = _jload(PLANS_FILE, {}).get(str(slot))
    return p if isinstance(p, dict) and isinstance(p.get("story"), dict) and p["story"].get("scenes") else None


CARTOON_CAST = os.path.join(HERE, "assets", "cartoon_cast.json")   # every character's cartoon design, kept for ever


def design_story_cast(story):
    """V1.2 (your wish): the moment a story is written (the 2 AM run too) the CHARACTER DESIGNER builds every
    character of THIS story from its look - hair, beard, clothes and colours, glasses, what they carry; a ghost
    as a ghost - and saves the designs with the story (and in the library: the same person looks the same in
    every episode)"""
    try:
        import character_designer
        chars = [c for c in (story.get("characters") or []) if isinstance(c, dict)]
        if chars:                                    # 1) the STRICT assistant: every detail from the whole story
            story["cartoon_extra"] = character_designer.enrich_from_story(story, llm=_gem_helper, log=log)
            story["cartoon_cast"] = character_designer.design_cast(chars, llm=_gem_helper, library=CARTOON_CAST, log=log)
            make_cutout_assets(story)                 # 2.5D parts (only with ART_MODE=cutout)
            nd = {n: r.get("audit", {}).get("not_drawn") for n, r in story["cartoon_cast"].items()
                  if r.get("audit", {}).get("not_drawn")}
            if nd:
                log("  not drawable yet (listed, never faked): " + "; ".join(f"{n}: {', '.join(v[:4])}" for n, v in nd.items())[:400])
    except Exception as e:
        log("  character designer skipped:", str(e)[:150])


def _cutout_image(prompt, ref_path, seed, w, h):
    """character art: ONLY the bot's own free Cloudflare account - never the reference-less backup (the same
    character must stay the same); when the free limit is used up this raises and the art maker PAUSES"""
    if CF_QUOTA_OUT:
        raise RuntimeError("Cloudflare free daily allocation used up (4006)")
    return _cf_request_all(CF_MODEL, prompt, ref_path, w, h, seed)


def make_cutout_assets(story):
    """2.5D (ART_MODE=cutout): the AI-drawn parts of every character of this story (only what is missing) and the
    illustrated backgrounds of its places. Pauses safely at the free limit; the report goes to the team report."""
    if env("ART_MODE").strip().lower() != "cutout" or MOCK:
        return None
    try:
        import cutout_assets as CA
        import location_assistant as LA
        reg = CA.Registry(os.path.join(HERE, "assets", "cartoon_parts"))
        recs = [{"name": n, "look": r.get("look", ""), "design": r.get("design", {})}
                for n, r in (story.get("cartoon_cast") or {}).items()]
        places = []
        for sc in story.get("scenes") or []:
            loc = LA.analyse({"place": sc.get("place", ""), "lines": sc.get("lines") or []})
            if (loc["location"], {}) not in places:
                places.append((loc["location"], {}))
        rep_ = CA.ensure_cast(recs, reg, _cutout_image, log=log, budget=int(env("ART_MAX_IMAGES") or 30), places=places[:3])
        STATE["cutout_report"] = rep_
        ok = sum(1 for r in rep_["characters"].values() if r["status"] == "ready")
        log(f"  2.5D art: {ok}/{len(rep_['characters'])} characters ready, {rep_['made']} pictures made"
            + (" - PAUSED at the free limit (the next run continues)" if rep_["paused"] else ""))
        return rep_
    except Exception as e:
        log("  2.5D art skipped:", str(e)[:200])
        return None


def save_plan(slot, plan):
    if isinstance(plan, dict) and isinstance(plan.get("story"), dict) and not plan["story"].get("cartoon_cast"):
        design_story_cast(plan["story"])
    plans = _jload(PLANS_FILE, {})
    today = dt.datetime.now(extras.IST).date()
    keep = {}
    for k, v in plans.items():                       # only today's and yesterday's - the file stays small
        try:
            if (today - dt.date.fromisoformat(k.split("@")[0])).days <= 1:
                keep[k] = v
        except Exception:
            pass
    keep[str(slot)] = plan
    _jsave(PLANS_FILE, keep)


def right_answers(history):
    """Who answered the last video's question right (for the shout-out)."""
    lastp = extras.last_post(history)
    if lastp and not MOCK and not lastp.get("continues", lastp.get("part") == 1) and \
            (lastp.get("mystery_answer") or lastp.get("hidden")):
        try:
            digit = lastp.get("mystery_answer") or lastp.get("hidden")
            names, ids = extras.winners(extras.post_comments(lastp.get("facebook"), lastp.get("youtube")), digit=digit)
            log(f"Right answers to the last video: {len(names)}")
            return names, ids
        except Exception as e:
            log("  right-answer check skipped:", str(e)[:120])
    return [], []


def pick_moments(scenes, story, n=4):
    """The 3-4 most gripping moments for a teaser: from different scenes, never from the ending."""
    ghosts = {str(c.get("name", "")).lower() for c in story.get("characters", [])
              if str(c.get("kind", "")).startswith("ghost")}
    cand = []
    last = max(2, int(len(scenes) * 0.8))
    first = 0 if len(scenes) < 8 else 1               # a short story: any scene may give a teaser moment
    for i in range(first, max(last, min(len(scenes), 3))):
        best, bs = None, -9
        lines = scenes[i].get("lines") or []
        for j, ln in enumerate(lines):
            tx = extras.strip_tags(str(ln.get("text", ""))).strip()
            if not 10 <= len(tx) <= 110:
                continue
            spk = str(ln.get("speaker", "narrator")).lower()
            sc = ((3 if ln.get("jump_scare") or ln.get("ghost_laugh") else 0) + (2 if spk in ghosts else 0)
                  + (0 if spk.startswith("narrat") else 2) + (1 if any(ch in tx for ch in "!?") else 0)
                  + (1 if str(ln.get("emotion", "")).lower() in ("terrified", "scream", "fear", "panic", "whisper",
                                                                    "eerie", "shocked") else 0))
            if sc > bs:
                best, bs = j, sc
        if best is not None:
            cand.append((bs, i, best))
    top = sorted(cand, reverse=True)[:n]
    pick = top[:1] + sorted(top[1:], key=lambda c: c[1])    # the scariest moment opens the teaser
    out = []
    for _s, i, j in pick:
        ln = dict(scenes[i]["lines"][j])
        for k in ("guess", "jump_scare", "_revealed"):
            ln.pop(k, None)
        out.append((i, [ln]))
    return out


def _slide(img_path, out, top="", bottom="", top_size=88, bright=0.72):
    """a 9:16 picture slide: the picture fills the screen, big words on top, a line of the story below"""
    from PIL import ImageEnhance
    VW, VH = 720, 1280
    img = Image.open(img_path).convert("RGB")
    s = max(VW / img.width, VH / img.height)
    img = img.resize((int(img.width * s) + 1, int(img.height * s) + 1))
    img = img.crop(((img.width - VW) // 2, (img.height - VH) // 2, (img.width - VW) // 2 + VW, (img.height - VH) // 2 + VH))
    img = ImageEnhance.Brightness(img).enhance(bright)
    d = ImageDraw.Draw(img)
    if top:
        rows, f, sz = extras._fit_text(d, extras.no_tofu(top), FONT, VW - 60, top_size, lines_max=2)
        y = 60
        for r in rows:
            tw = d.textlength(r, font=f)
            d.text(((VW - tw) / 2, y), r, font=f, fill=(255, 215, 0), stroke_width=max(4, sz // 11), stroke_fill=(0, 0, 0))
            y += int(sz * 1.25)
    if bottom:
        rows, f, sz = extras._fit_text(d, extras.no_tofu(bottom), FONT, VW - 70, 50, lines_max=3)
        y = int(VH * 0.74)
        for r in rows:
            tw = d.textlength(r, font=f)
            d.text(((VW - tw) / 2, y), r, font=f, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
            y += int(sz * 1.3)
    img.save(out, quality=92)
    return out


def voiceless_teaser(parts, story, title, when, out):
    """v109: the morning teaser WITHOUT any voice (it used 4-6 of the day's Gemini voice requests): the story's
    pictures, the frightening words big from the first frame, its scariest lines as text, heartbeats and hits -
    then the title and when it comes. The voices are kept for the full stories."""
    np = _np()
    rnd = np.random.default_rng(11)
    pics = [p_["image"] for p_ in parts if p_.get("image") and os.path.exists(p_["image"])]
    if len(pics) < 2:
        raise RuntimeError("no pictures")
    lines = [extras.strip_tags(str(p_["lines"][0].get("text", ""))) for p_ in parts[:-1] if p_.get("lines")]
    big = reel_words(story, title)
    clips, k = [], 0
    hit = synth("scare_hit", int(SR * 1.6), rnd)
    beat = synth("heartbeat", int(SR * 3.2), rnd) * 0.7
    for i, pic in enumerate(pics[:5]):
        k += 1
        sl = _slide(pic, os.path.join(WORK, f"vt_{k}.jpg"), top=big, bottom=lines[i] if i < len(lines) else "")
        snd = hit.copy() if i == 0 else beat.copy()
        clips.append(_still_clip(sl, snd, 2.0 if i == 0 else 3.0, os.path.join(WORK, f"vt_{k}.mp4"), zoom=True))
    k += 1
    end = _card(os.path.join(WORK, "vt_end.jpg"), [re.sub(r"\s*\|.*$", "", title).strip(), when], [66, 58],
                [(255, 225, 0), (255, 60, 60)], bg=pics[-1])
    clips.append(_still_clip(end, signature_sting(), 3.0, os.path.join(WORK, f"vt_{k}.mp4")))
    lst = os.path.join(WORK, "vt.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(c)}'\n" for c in clips)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-movflags", "+faststart", out])
    log(f"Teaser WITHOUT voices ready ({len(clips)} pictures) - no Gemini voice used")
    return out


def make_plan_teaser(plan, slot_hour, out_portrait):
    """A teaser (under a minute) for a story written this morning: its most gripping moments with pictures and
    voices, then the title and only the time of day ('আজ রাতে') - never a clock time."""
    global FONT
    import copy
    story = copy.deepcopy(plan["story"])
    lang, special = plan["lang"], plan.get("special") or ""
    L = LANGS[lang]
    FONT = find_font(lang)
    clean_story_text(story)
    sync_sounds(story)
    fix_speakers(story)
    NAME_LOCAL.update({str(c["name"]).lower(): str(c.get("name_local") or c["name"]) for c in story["characters"]})
    mark_reveals(story)
    if special in SERIES_IDS:
        fixed = series_cast(special, plan.get("theme"), (plan.get("state") or {}).get("crossover"))
        have = {str(c.get("name", "")).lower() for c in story.get("characters", [])}
        story["characters"] += [b for b in fixed if b["name"].lower() not in have]
    moments = pick_moments(story["scenes"], story, n=3)   # short and sharp: ~25-35 seconds
    if len(moments) < 2:
        raise RuntimeError("not enough gripping moments for a teaser")
    cast = Cast(story)
    voices = Voices(lang, cast)
    seed = random.randint(1, 1_000_000)
    make_cast_sheet(cast, os.path.join(WORK, "cast.jpg"), seed)
    parts, last_img = [], None
    for k, (i, lines) in enumerate(moments):
        s = story["scenes"][i]
        pic = lines[0].get("image") if isinstance(lines[0].get("image"), dict) else {}
        action = pic.get("prompt") or lines[0].get("shot") or s.get("action", "")
        if lines[0].get("en"):
            action = f"{action}. It must show exactly this moment: \"{lines[0]['en']}\""
        names = pic.get("characters") if isinstance(pic.get("characters"), list) else s.get("characters")
        p = os.path.join(WORK, f"tz_{k:02d}.jpg")
        if not make_image(cast, action, s.get("place", ""), names, p, seed + k):
            p = last_img
        if not p:
            continue
        last_img = p
        parts.append({"image": p, "lines": lines, "sounds": [], "mood": "scary", "voices": voices,
                      "place": f"{s.get('place', '')} {story.get('setting', '')}"})
    if len(parts) < 2:
        raise RuntimeError("no pictures for the teaser")
    title = re.sub(r"\s*\|.*$", "", str(story.get("title", ""))).strip()
    when = when_words(lang, slot_hour, 0)
    parts.append({"image": last_img, "lines": [{"speaker": "narrator", "emotion": "eerie",
                  "text": (f"{when}... " + (extras.TRUE_LABEL[lang] + "... " if story.get("true_label") else "")
                           + (f"{title}। পুরো গল্প শুনতে পেজটা ফলো করে রাখুন।" if lang == "bn" else
                              f"{title}। पूरी कहानी सुनने के लिए पेज फ़ॉलो कीजिए।"))}],
                  "sounds": ["wind"], "mood": "creepy", "voices": voices})
    STING_AT[0] = len(parts) - 1                    # the show's sound with the title, at the end
    STORY_PART[0] = 0
    HOOK_TEXT[0] = str(story.get("tagline") or story.get("thumbnail_text") or "").strip()
    cat = plan.get("cat") or category_of(slot_hour)
    STATE["top_text"] = (f"{SHOW_NAME[lang].get(slot_hour, SHOW_NAME[lang][EVENING])} · {HORROR_CATS[cat][lang]}", title)
    if env("MORNING_TEASER_VOICE") != "1":           # v109: no Gemini voice for the morning teaser
        try:
            voiceless_teaser(parts, story, title, when, out_portrait)
            return title, when, story
        except Exception as e:
            log("  teaser without voices failed - the spoken one:", str(e)[:150])
    wide = os.path.join(WORK, "teaser_wide.mp4")
    os.environ["TTS_SPEAKERS_PER_REQUEST"] = "2"      # a teaser has only a few short lines: fewer voice requests
    VOICE_CONTEXT[0] = "teaser"
    try:
        build_video(parts, lang, wide)
    finally:
        os.environ.pop("TTS_SPEAKERS_PER_REQUEST", None)
        VOICE_CONTEXT[0] = "main"
    # v108 (Facebook: 80% gone by the 2nd second of the morning teaser): no silent first second, and the BIG
    # frightening words of the thumbnail on top ('ওই চরে যেও না!') - those Reels got the most views - title small
    t0_ = 0.0
    try:
        if TIMELINE[1]:
            t0_ = max(0.0, float(TIMELINE[1][0][0]) - 0.1)
    except Exception:
        t0_ = 0.0
    extras.make_teaser(wide, t0_, duration(wide), out_portrait, FONT, reel_words(story, title), when, WORK,
                       tagline=title, colors=((255, 230, 0), (200, 0, 20)))
    return title, when, story


def _teaser_short(reel, title, story, desc, tags, lang, at):
    """A morning teaser as a YouTube Short, published at its time."""
    try:
        extras.PUBLISH["at"], extras.PUBLISH["used"] = at, False
        loc = extras.shorts_localizations(
            extras.yt_localizations(title, story.get("description") or desc, lang, env("GEMINI_API_KEY")), desc)
        log("YouTube teaser Short:", post_to_youtube(reel, None, f"{title[:80]} #Shorts", desc, tags, lang, loc))
    except Exception as e:
        log("  teaser Short skipped:", str(e)[:200])


def morning_teasers(history):
    """MORNING RUN (no morning story any more): writes today's afternoon and night stories, and posts a teaser
    for each, one hour apart. The afternoon and night runs then make their videos from exactly these stories."""
    global WORK
    done = _jload(TEASERS_FILE, {})
    if done.get(str(SLOT)) and not MOCK and env("FORCE_TEASERS") != "1":
        log("This morning's teasers are already out - nothing to do.")
        return
    day = dt.datetime.now(extras.IST).date().isoformat()
    first = dt.datetime.now(extras.IST).replace(hour=int(env("TEASER_HOUR") or 9), minute=0, second=0, microsecond=0)
    hist2, base_work, out = list(history), WORK, []
    gd_due, held_short = None, None
    try:
        gd_due = ghost_dict_due()                    # v63: is today the ghost dictionary's day?
        if gd_due:
            log(f"Today's ghost dictionary: no. {gd_due[1]} - {gd_due[0][2]} (after the teasers)")
    except Exception as e:
        log("  ghost dictionary check skipped:", str(e)[:100])
    try:                                             # v68: stories (if last night failed), today's thumbnail
        morning_prepare(day, history)                # pictures FIRST, the title list, your Telegram pictures
    except Exception as e:
        log("  morning preparation skipped:", str(e)[:150])
    for n, h in enumerate((NOON, EVENING)):
        key = f"{day}@{h}"
        plan = load_plan(key)
        if not plan:
            log(f"=== Writing the story for {when_words('bn', h, 0)} ({key}) ===")
            STATE.clear()
            SCRIPTS.clear()
            try:
                plan = choose_and_write(h, hist2)
                plan = json.loads(json.dumps(plan, ensure_ascii=False, default=list))
                save_plan(key, plan)
                push_now([PLANS_FILE, MY_STORIES], f"story written for {key}")
            except Exception as e:
                log(f"  the story for {key} could not be written now ({str(e)[:200]}) - its own run will write it")
                continue
        if h == NOON:                                # how much of Gemini's day the 2 PM story will need
            try:
                NOON_NEED[0] = estimate_requests(plan["story"])
                log(f"  the 2 PM story will need about {NOON_NEED[0]} voice requests - kept for it")
            except Exception:
                NOON_NEED[0] = 0
        try:
            if cartoon25d_on():
                if not _cinematic_shots_missing(plan, key)["complete"]:
                    _build_plan_cinematic_shots(plan, key, max_new=int(env("PREP_MAX_IMAGES") or 40))
                    push_now([CINEMATIC_SHOTS_DIR], f"morning cinematic 2D shots for {key}")
            else:
                _build_plan_painted2d_assets(plan, key, max_new=int(env("PREP_MAX_IMAGES") or 35))
                push_now([os.path.join(ASSETS, "characters"), os.path.join(ASSETS, "painted2d_prep")],
                         f"morning painted 2D assets for {key}")
        except Exception as e_mp:
            log(f"  morning visual assets note ({key}):", str(e_mp)[:120])
        hist2.append({"theme": plan.get("theme"), "title": plan["story"].get("title"), "lang": plan.get("lang"),
                      "category": plan.get("cat"), "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
                      "viewer_names": [p[0] for p in ((plan.get("state") or {}).get("viewer_names") or [])]})
        if env("TEASER_VOICE") != "1":
            # (13 Nov 2026) NO separate teaser with its own voice any more: the teaser is cut from the FINISHED video
            # itself (made 3 hours before its time) and posted right away - no extra voice needed
            continue
        try:
            WORK = os.path.join(base_work, f"teaser_{h}")
            shutil.rmtree(WORK, ignore_errors=True)
            os.makedirs(WORK)
            GEMINI_CACHE.clear()
            reel = os.path.join(WORK, "teaser.mp4")
            title, when, story = make_plan_teaser(plan, h, reel)
            log(f"Teaser for {when}: {title} ({duration(reel):.0f} s)")
            out.append(reel)
            if DRY_RUN or MOCK:
                continue
            at = max(first + dt.timedelta(hours=n), dt.datetime.now(extras.IST) + dt.timedelta(minutes=15))
            L = LANGS[plan["lang"]]
            page = env(f"PAGE_NAME_{plan['lang'].upper()}") or env("PAGE_NAME") or L["page_default"]
            tags = [t if str(t).startswith("#") else "#" + str(t).replace(" ", "") for t in story.get("hashtags", [])[:5]]
            desc = (f"{title}\n\n{when} পুরো গল্প - {page} ফলো করে রাখুন।" if plan["lang"] == "bn" else
                    f"{title}\n\n{when} पूरी कहानी - {page} को फ़ॉलो कीजिए।") + "\n\n" + " ".join(tags)
            if env("FB_REELS") != "0":
                try:
                    extras.FEED["priority"] = True       # (the day's teaser always goes)
                    try:
                        log("Facebook teaser Reel:", extras.fb_post_reel(reel, desc, at=at))
                    finally:
                        extras.FEED["priority"] = False
                    if env("MORNING_STORY") != "0":   # and on the page Story (24 hours at the top of the feed)
                        try:
                            sid = extras.fb_post_story(reel)
                            if sid:
                                log("  teaser on the Facebook Story:", sid)
                        except Exception as e:
                            log("  Facebook Story skipped:", str(e)[:150])
                except Exception as e:
                    log("  teaser Reel skipped:", str(e)[:200])
            if extras.yt_extra_ok() and env("YT_SHORTS") != "0":
                if gd_due and h == EVENING:            # v63: today the ghost dictionary takes this Short's place
                    held_short = (reel, title, story, desc, tags, plan["lang"], at)    # (YouTube's daily limit)
                    log("  YouTube: today the ghost dictionary Short takes this teaser's place (Facebook as always)")
                else:
                    _teaser_short(reel, title, story, desc, tags, plan["lang"], at)
        except Exception as e:
            log(f"  teaser for {key} skipped: {str(e)[:200]} (the story itself is saved for its run)")
        finally:
            WORK = base_work
    if gd_due:                                       # v63: Thursday - the ghost dictionary (11 AM)
        yt_done = False
        try:
            yt_done = make_ghost_dictionary(gd_due)
        except Exception as e:
            log("  ghost dictionary skipped this week:", str(e)[:200])
        finally:
            WORK = base_work
        if held_short and not yt_done:               # the ghost film did not reach YouTube: the teaser after all
            r_, t_, s_, d_, tg_, l_, at_ = held_short
            _teaser_short(r_, t_, s_, d_, tg_, l_, max(at_, dt.datetime.now(extras.IST) + dt.timedelta(minutes=15)))
    done[str(SLOT)] = dt.datetime.now(extras.IST).isoformat(timespec="minutes")
    _jsave(TEASERS_FILE, {k: v for k, v in done.items() if k >= (dt.date.today() - dt.timedelta(days=7)).isoformat()})
    for job_ in (daily_text_short, weekly_ambience):   # v83: no voice needed for either
        try:
            WORK = os.path.join(base_work, job_.__name__)
            shutil.rmtree(WORK, ignore_errors=True)
            os.makedirs(WORK)
            if job_(history):
                save_history(history)
        except Exception as e:
            log(f"  {job_.__name__} skipped:", str(e)[:200])
        finally:
            WORK = base_work
    push_now([PLANS_FILE, TEASERS_FILE, MY_STORIES], "morning teasers posted")
    log(f"Morning done: {len(out)} teaser(s); the afternoon and night videos will use these stories")


BIBLE_FILE = os.path.join(HERE, "assets", "series_bible.json")    # what our series heroes have lived through
SERIES_BIBLE = {   # how our recurring people speak and behave - the same in every episode
    "bhairab": ("BHAIRAB THAKUR speaks slowly, in few words, calm even in the worst moment; dry humour; calls Paltu "
                "'ওরে পল্টু'; never shouts; explains the old beliefs simply. PALTU talks fast when scared, makes "
                "jokes to hide his fear, loves food, calls him 'ঠাকুরমশাই' (only now and then - never line after line "
                "starting with the same call); in the end he is always brave once."),
    "taranath": ("TARANATH speaks like a tired old man who has seen too much: slow, honest about his fear and his "
                 "mistakes, never boasting, sometimes stops and stares at the rain. KISHORI is curious, polite, "
                 "asks short hushed questions, calls him 'তারানাথবাবু'."),
    "karna": ("NILKANTHA ACHARYA speaks softly, carefully, like a man carrying a guilt; he is afraid of the "
              "Pishachini but never shows it to Bapi. BAPI is sharp, a little cheeky, modern, does not believe at "
              "first, calls him 'মামা'."),
}


ARC_WHO = ("THE SHADOW BEHIND THE CASES (our own invention - the thread that runs through the whole series): somewhere "
           "in Bengal an unseen tantrik, known only as 'কালো সাধু' (the Black Sadhu), wakes old spirits on purpose. "
           "Nobody has seen his face. His sign: a small trident drawn in black ash ('কালো ছাইয়ের ত্রিশূল') left at the "
           "haunted place. Bhairab Thakur has been following this sign for years and does not talk about it.\n")


def arc_rule(special, part, total, prev):
    """v70: the Bhairab Thakur cases share one hidden enemy. In a normal case only his sign is found (one quiet
    moment); the month's LAST case is the meeting with him. Returns the rule for the writer ('' for other series)."""
    if special != "bhairab" or env("SERIES_ARC") == "0":
        return ""
    now = dt.datetime.now(extras.IST)
    last = ((now.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)).day
    later = sum(1 for d in range(now.day + 1, last + 1) if category_of(EVENING, now.replace(day=d)) == "rohoshyo")
    need = max(1, int(total or 1))
    # the last case that still ENDS in this month (a case begun on the month's last evening belongs to the next one)
    finale = ((prev or {}).get("arc") == "finale" if part and part >= 2 else
              later >= need - 1 and later - (need - 1) < need)
    STATE["arc"] = "finale" if finale else "sign"
    if finale:
        log("Bhairab Thakur: the month's last case - he meets the Black Sadhu")
        return ("\n" + ARC_WHO + "THIS IS THE MONTH'S LAST CASE - THE MEETING: the haunting of this case leads Bhairab to the "
                "Black Sadhu's own ritual place. They meet at last - a calm, cold voice and a figure whose face stays in "
                "shadow (give him 2-5 spoken lines; speaker name 'Kalo Sadhu'). Bhairab breaks his ritual and frees the "
                "spirits he woke; the Sadhu slips away into the dark with one quiet promise to return. The case itself is "
                "fully solved - only he stays unknown" + (" (the meeting comes in the LAST part)." if need > 1 else ".")
                + "\n")
    return ("\n" + ARC_WHO + "IN THIS CASE his sign appears ONCE, small, near the end: Bhairab notices the black-ash trident, "
            "goes silent for a moment, and when Paltu asks he only says something like 'আবার সে।' It is never explained and "
            "never the main plot - the case is complete without it. Do not show the Sadhu himself.\n")


def bible_rule(special):
    """The series' character book + the cases already told (so a new episode may remember them and never
    contradicts them)."""
    if special not in SERIES_BIBLE:
        return ""
    past = (_jload(BIBLE_FILE, {}).get(special) or [])[-8:]
    txt = "\nSERIES CHARACTER BOOK (keep them exactly like this): " + SERIES_BIBLE[special] + "\n"
    if past:
        txt += ("CASES ALREADY TOLD (they really happened to them - one may be remembered in passing if it fits, "
                "never contradicted, never retold): " + " | ".join(f"{c.get('title')}: {c.get('summary', '')}"
                                                              for c in past) + "\n")
    return txt


def bible_add(special, title, summary):
    if special not in SERIES_BIBLE:
        return
    b = _jload(BIBLE_FILE, {})
    lst = b.setdefault(special, [])
    t = re.sub(r"\s*\|.*$", "", str(title)).strip()
    if any(c.get("title") == t for c in lst):
        return
    lst.append({"title": t, "summary": str(summary or "")[:300],
                "date": dt.datetime.now(extras.IST).date().isoformat()})
    b[special] = lst[-30:]
    _jsave(BIBLE_FILE, b)


MY_STORIES = os.path.join(HERE, "assets", "my_stories.json")      # stories YOU send on Telegram
TTS_USAGE = os.path.join(HERE, "assets", "tts_usage.json")        # free voice requests used today


def creator_inbox(status=None):
    return extras.creator_inbox(MY_STORIES, "horror", status)


THUMB_B = os.path.join(HERE, "assets", "thumb_b")                   # second thumbnails (for weak videos)


def bot_status():
    """What 'অবস্থা' on Telegram answers for this bot."""
    hist = load_history()
    lines = []
    last = next((h for h in reversed(hist) if h.get("facebook") or h.get("youtube")), None)
    if last:
        try:
            when = dt.datetime.fromisoformat(str(last.get("date"))).astimezone(extras.IST).strftime("%d %b %I:%M %p")
        except Exception:
            when = ""
        lines.append(f"শেষ ভিডিও: {re.sub(r'[|].*$', '', str(last.get('title', '')))[:50].strip()} ({when}) "
                     + " ".join(x for x in ("FB ✓" if last.get("facebook") else "FB ✗",
                                            "YT ✓" if last.get("youtube") else "YT ✗")))
    u = _jload(TTS_USAGE, {})
    if isinstance(u, dict):
        used = u.get("used", 0) if u.get("day") == extras._pacific_day() else 0
        lines.append(f"Gemini গলা আজ: {used} / {env('TTS_DAY_BUDGET') or 36} request খরচ (দুপুর দেড়টায় নতুন করে শুরু)")
        if env("GOOGLE_TTS_KEY"):
            lines.append(f"Chirp গলা এই মাসে: {extras.chirp_used(TTS_USAGE)} / {env('CHIRP_MONTH_CAP') or 900000} অক্ষর")
    plans = _jload(PLANS_FILE, {})
    today = dt.datetime.now(extras.IST).date().isoformat()
    ready = [k.split("@")[1] for k in (plans or {}) if str(k).startswith(today)]
    if ready:
        lines.append("আজকের লেখা গল্প তৈরি: " + ", ".join({"14": "দুপুর", "20": "রাত"}.get(h, h) for h in sorted(ready)))
    return lines


TRUE_WEB_FILE = os.path.join(HERE, "assets", "true_web.json")
TRUE_WEB_RULE = (
    "\nA REAL REPORTED HAUNTING - today's story is BASED ON TRUE EVENTS, from public accounts (news, books, local "
    "history) of {place} ({era}):\n<<<{text}>>>\nKeep the REAL place, the time and the strange things people "
    "reported as the core and never change them; build our radio drama around them. The people of our story are "
    "INVENTED (never a real private person's name, house number or phone; officials only by their role). Do not claim "
    "anything the accounts do not say is proven - what people SAW and FELT is told as what they reported. The narrator's "
    "first lines say the story is based on a real incident / a real account from {place}.\n")


def true_web_story(history, lang):
    """v115 (your wish): when you sent no true story, Gemini SEARCHES GOOGLE for a real, reported ghost incident
    or haunted place in a West Bengal district / town (newspapers, books, local history - never a film or a
    made-up web story), district after district. Only an account with real web sources is used; the sources go into
    the video description. Returns {place, district, era, title_en, what_is_reported, sources} or None."""
    key = env("GEMINI_API_KEY")
    if MOCK or not key:
        return None
    data = _jload(TRUE_WEB_FILE, {})
    data = data if isinstance(data, dict) else {}
    used = data.get("used") or []
    order = sorted(DISTRICT, key=lambda d: sum(1 for u in used if u.get("d") == d))
    for d in order[:3]:
        dn = DISTRICT[d][2] if len(DISTRICT[d]) > 2 else d
        avoid = [u.get("title_en", "") for u in used if u.get("d") == d][-12:]
        prompt = (f"Search the web (Google) for a REAL, documented ghost incident or haunted place in {dn} district, "
                  "West Bengal, India - any town or village of the district. It must be reported in newspapers, books, "
                  "local history or well-known local accounts (NOT a film, a web series, a novel or a made-up internet "
                  "story)." + (f" Not these (already used): {avoid}." if avoid else "") + " Pick ONE. Reply with ONLY "
                  "a JSON object: {\"found\": true, \"place\": \"town / village, district\", \"era\": \"when it "
                  "happened or was reported\", \"title_en\": \"short name of the account\", \"what_is_reported\": "
                  "\"8-12 sentences in English: exactly what the sources say happened / what people report (no real "
                  "private person's name)\"} - or {\"found\": false} if nothing reliable exists.")
        for model in gemini_models(key)[:3]:
            if model in TEXT_DAY_OUT:
                continue
            try:
                r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                                  json={"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
                                        "generationConfig": {"temperature": 0.3}}, timeout=180)
                if not r.ok:
                    log(f"  true-story search: {model} {r.status_code}")
                    continue
                cand = r.json()["candidates"][0]
                txt = "".join(p_.get("text", "") for p_ in cand["content"]["parts"])
                ans = extras.load_json_loose(txt)
                chunks = ((cand.get("groundingMetadata") or {}).get("groundingChunks") or [])
                srcs = [{"title": (c.get("web") or {}).get("title", ""), "url": (c.get("web") or {}).get("uri", "")}
                        for c in chunks if (c.get("web") or {}).get("uri")]
            except Exception as e:
                log(f"  true-story search: {model} {str(e)[:100]}")
                continue
            if isinstance(ans, dict) and ans.get("found") and len(str(ans.get("what_is_reported", ""))) > 200 and srcs:
                for s_ in srcs[:5]:                    # (Google gives redirect links: the real page's address)
                    try:
                        rr = requests.head(s_["url"], allow_redirects=True, timeout=20)
                        if rr.url and "grounding-api-redirect" not in rr.url:
                            s_["url"] = rr.url
                    except Exception:
                        pass
                ans.update(district=d, sources=srcs[:5])
                used.append({"d": d, "title_en": ans.get("title_en", ""), "place": ans.get("place", ""),
                             "date": dt.datetime.now(extras.IST).date().isoformat(), "sources": srcs[:5]})
                data["used"] = used[-300:]
                _jsave(TRUE_WEB_FILE, data)
                push_now([TRUE_WEB_FILE], "true story found on the web")
                log(f"  TRUE STORY from the web: {ans.get('title_en')} - {ans.get('place')} ({len(srcs)} source(s))")
                return ans
            break                                     # (this district: nothing reliable - the next one)
    log("  no reliable true account found on the web today - our own story instead (no 'true' label)")
    return None


# ===================== V8: AUTO_DISCOVER (discovery.py) =====================
DISCOVERY_LEDGER = os.path.join(HERE, "assets", "discovery_ledger.json")
TOPIC_QUEUE = os.path.join(HERE, "assets", "topic_queue.json")
INSPIRED_RULE = (
    "\nINSPIRED BY A REPORTED ACCOUNT - today's story is a FICTIONAL story INSPIRED by this public account of "
    "{place} ({era}):\n<<<{text}>>>\nTake only its atmosphere and its central strange happening; the people, the "
    "events and the ending are our own invention (never a real private person's name). The narrator's first lines say "
    "honestly that this is a story inspired by a reported incident - NOT that it is a true story.\n")


def _gemini_search_json(prompt):
    """Gemini + Google Search grounding -> (json dict, [{title, url}]) - the same free key and models as before"""
    key = env("GEMINI_API_KEY")
    if MOCK or not key:
        return None, []
    for model in gemini_models(key)[:3]:
        if model in TEXT_DAY_OUT:
            continue
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
                                    "generationConfig": {"temperature": 0.2}}, timeout=180)
            if not r.ok:
                log(f"  discovery research: {model} {r.status_code}")
                continue
            cand = r.json()["candidates"][0]
            ans = extras.load_json_loose("".join(p_.get("text", "") for p_ in cand["content"]["parts"]))
            chunks = ((cand.get("groundingMetadata") or {}).get("groundingChunks") or [])
            srcs = [{"title": (c.get("web") or {}).get("title", ""), "url": (c.get("web") or {}).get("uri", "")}
                    for c in chunks if (c.get("web") or {}).get("uri")]
            return ans, srcs
        except Exception as e:
            log(f"  discovery research: {model} {str(e)[:100]}")
    return None, []


def _used_subjects(history):
    out = []
    for h in history[-250:]:
        out += [str(h.get(k) or "") for k in ("theme", "trend_used", "title", "source") if h.get(k)]
    td = _jload(TRUE_WEB_FILE, {})
    out += [u.get("title_en", "") for u in (td.get("used") or [])] if isinstance(td, dict) else []
    import discovery
    out += discovery.used_titles(DISCOVERY_LEDGER)
    return [x for x in out if x]


def discover_topic(history, lang, cat, slot_hour, report_only=False):
    """V8 AUTO_DISCOVER: no story or topic from you needed. Returns the chosen subject (see discovery.discover) or
    None (then the story is chosen exactly as before V8). Switches: /autodiscover_off on Telegram, or the GitHub
    Variable AUTO_DISCOVER=0; /topic_mode chooses true-incident / trending / mixed."""
    import control
    import discovery
    if MOCK and not report_only:
        return None
    cs = control.get(HERE)
    if not cs.get("autodiscover", True):
        log("  AUTO_DISCOVER is off (Telegram /autodiscover_off) - the story is chosen the old way")
        return None
    mode = cs.get("topic_mode", "AUTO_DISCOVER")
    tq = _jload(TOPIC_QUEUE, {})
    tq = tq if isinstance(tq, dict) else {}
    used_user = set(tq.get("used_user") or [])
    users = [u for u in (cs.get("user_topics") or []) if u.get("id") not in used_user]
    if mode == "USER_SUPPLIED" and not users:
        log("  topic mode USER_SUPPLIED and no topic from you - the story is chosen the old way")
        return None
    last = [e for e in (_jload(DISCOVERY_LEDGER, {}) or {}).get("entries", []) if e.get("selected")][-1:]
    last_cls = last[0].get("story_class") if last else None
    prefer = {"TRUE_INCIDENT_PRIORITY": "true", "TRENDING_TOPIC_PRIORITY": "trend"}.get(
        mode, "trend" if last_cls in ("true", "inspired") else "mixed")      # (the mix: true and trending take turns)
    np_ = cs.get("next_prefer") or {}
    if np_.get("day") == dt.datetime.now(extras.IST).date().isoformat() and np_.get("prefer") in ("true", "trend"):
        prefer = np_["prefer"]                        # ('আজ নিজে সত্য ঘটনা খুঁজে গল্প বানাও' on Telegram)
    trends_, ytop_ = list(STATE.get("trends") or []), []
    try:
        if not trends_:
            trends_ = extras.trending_topics("horror", lang, ASSETS, cat)
        td_ = _jload(os.path.join(ASSETS, "trends.json"), {})
        ytop_ = (td_.get(f"horror_{lang}_{cat}") or td_.get(f"horror_{lang}") or {}).get("youtube_top") or []
    except Exception as e:
        log("  discovery: trend list skipped:", str(e)[:100])
    try:
        out = discovery.discover(_used_subjects(history), gemini_search=_gemini_search_json, prefer=prefer,
                                 trend_topics=trends_, youtube_top=ytop_, user_topics=users,
                                 ledger_path=DISCOVERY_LEDGER, slot=SLOT)
    except Exception as e:
        log("  AUTO_DISCOVER failed - the story is chosen the old way:", str(e)[:150])
        _tg_text(f"⚠️ বিষয়-সন্ধান এবার কাজ করেনি ({str(e)[:80]}) - আগের নিয়মে গল্প হবে। কোনো খোঁজ হয়েছে বলে দাবি করা হচ্ছে না।")
        return None
    if out and out.get("class") == "fiction" and prefer != "trend" and env("TRUE_WEB") != "0" and not users:
        try:                                         # the old district-by-district true-story search, as before
            tw_ = true_web_story(history, lang)
        except Exception as e:
            tw_ = None
            log("  true story from the web skipped:", str(e)[:150])
        if tw_:
            ver_ = discovery.classify_sources(tw_.get("sources") or [],
                                              [w for w in re.split(r"[,\s]+", str(tw_.get("place", ""))) if len(w) > 3][:4])
            cls_ = "true" if len(ver_) >= 2 and any(v["credible"] for v in ver_) else "inspired" if ver_ else None
            if cls_:
                out = dict(out, **{"class": cls_, "theme": f"a real reported haunting: {tw_.get('title_en') or tw_.get('place')}",
                                   "title": tw_.get("title_en", ""), "sources": ver_, "kind": "true_web",
                                   "dossier": {"place": tw_.get("place", ""), "era": tw_.get("era", ""),
                                               "what_is_reported": tw_.get("what_is_reported", ""), "district": tw_.get("district")},
                                   "report_bn": f"জেলাভিত্তিক খোঁজে পাওয়া: {tw_.get('title_en', '')} · "
                                                + discovery.KIND_BN[cls_] + f" · {len(ver_)}টি উৎস-পাতা নিজে মিলিয়েছে"})
    if out and out.get("user_id") is not None and not report_only:
        tq["used_user"] = sorted(used_user | {out["user_id"]})[-200:]
        _jsave(TOPIC_QUEUE, tq)
    if not report_only:
        try:
            push_now([p for p in (DISCOVERY_LEDGER, TOPIC_QUEUE) if os.path.exists(p)], "discovery ledger")
        except Exception:
            pass
    if out:
        log(f"  AUTO_DISCOVER: {out.get('report_bn')}")
        d_ = out.get("dossier") or {}
        if d_.get("claim_kinds") or d_.get("what_is_reported"):
            _tg_text("🗂️ গবেষণা-নথি (শুধু আপনার জন্য, কোথাও প্রকাশ হয় না):\n"
                     f"বিষয়: {out.get('title', '')[:90]}\nস্থান: {d_.get('place') or 'অজানা'} · সময়: {d_.get('era') or 'অজানা'}\n"
                     f"শ্রেণি: {discovery.KIND_BN.get(out.get('class'), '')}\n"
                     + ("দাবির ধরন: " + ", ".join(f"{k} {v}" for k, v in (d_.get("claim_kinds") or {}).items()) + "\n"
                        if d_.get("claim_kinds") else "")
                     + "\n".join(f"• {s_.get('site')}: {s_.get('url')}" for s_ in (out.get("sources") or [])[:5]))
    return out


def paused_now():
    """V8: paused by the old way ('বন্ধ' read by a story run) OR by the Telegram poller; a 'চালু' through the
    poller also ends an older pause."""
    import control
    cs = control.get(HERE)
    legacy = extras.bot_paused(MY_STORIES)
    if legacy and cs.get("resumed_at"):
        d_ = _jload(MY_STORIES, {})
        since_ = str(((d_ or {}).get("paused") or {}).get("since") or "")
        if since_ and since_ < str(cs["resumed_at"]):
            d_.pop("paused", None)
            _jsave(MY_STORIES, d_)
            legacy = False
            log("  the older pause was ended by your 'চালু' on Telegram")
    import control as _c
    return legacy or _c.paused(cs)


def discover_now(history):
    """V8 /discover_now: runs the whole topic search now and reports the candidates on Telegram (nothing is
    written or posted; the real story run searches again with the newest data)."""
    import discovery
    slot_hour = EVENING if dt.datetime.now(extras.IST).hour >= 12 else NOON
    out = discover_topic(history, "bn", category_of(slot_hour), slot_hour, report_only=True)
    led = (_jload(DISCOVERY_LEDGER, {}) or {}).get("entries") or []
    last = led[-1] if led else {}
    lines = [f"🧭 বিষয়-সন্ধান এখনই চালানো হল ({len(last.get('queries') or [])}টি খোঁজ, {last.get('pool_size', 0)}টি বিষয়):"]
    for c in (last.get("candidates") or [])[:8]:
        sc = (c.get("scores") or {}).get("total")
        lines.append(f"{'✅' if c.get('eligible') else '✖️'} {str(c.get('title'))[:70]} ({c.get('source') or c.get('kind')}, স্কোর {sc})"
                     + (f" - {'; '.join(c.get('why') or [])[:80]}" if c.get("why") else ""))
    fails = [q for q in (last.get("queries") or []) if q.get("error")]
    if fails:
        lines.append(f"⚠️ {len(fails)}টি উৎস এবার সাড়া দেয়নি (যেমন {fails[0].get('source')}) - সেগুলো খোঁজা হয়েছে বলে ধরা হয়নি।")
    lines.append("পছন্দ: " + (out.get("report_bn") if out else "উপযুক্ত কিছু মেলেনি - পরের গল্প আগের নিয়মে হবে"))
    _tg_text("\n".join(lines))
    try:
        push_now([DISCOVERY_LEDGER], "discovery report")
    except Exception:
        pass
    return out


def apply_discovery(d, extra_rules):
    """the chosen subject -> theme + writing rules + labels (true / inspired / fiction)"""
    cls = d.get("class")
    dz = d.get("dossier") or {}
    STATE["discovery"] = {"id": d.get("id"), "report_bn": d.get("report_bn"), "class": cls}
    STATE["story_class"] = cls
    theme = d.get("theme") or d.get("title")
    if cls == "true":
        STATE["creator_true"] = True                  # 'সত্য ঘটনা অবলম্বনে' (2+ checked sources)
        STATE["true_sources"] = d.get("sources") or []
        if dz.get("district"):
            STATE["district"] = STATE.get("district") or dz.get("district")
        extra_rules += TRUE_WEB_RULE.format(place=dz.get("place", ""), era=dz.get("era", ""),
                                            text=dz.get("what_is_reported", ""))
    elif cls == "inspired":
        STATE["true_sources"] = d.get("sources") or []
        extra_rules += INSPIRED_RULE.format(place=dz.get("place", ""), era=dz.get("era", ""),
                                            text=dz.get("what_is_reported", ""))
    else:
        STATE["trend_used"] = d.get("title")
    return theme, extra_rules


def take_creator_story():
    return extras.take_creator_story(MY_STORIES, "horror")


CREATOR_RULE = (
    "\nTHE CREATOR'S OWN STORY - written by our page's creator. THIS is today's story; build the whole video on it:\n"
    "<<<{text}>>>\n"
    "Keep its people, places, events, their ORDER, its twist and its ending exactly as the creator wrote them. "
    "Turn it into our radio drama: living dialogue for its people, the narrator's bridges, sensory detail and "
    "sounds, small connecting moments - so it reaches the planned length by LIVING its own scenes, never by adding "
    "new main events, new main characters or a different ending. If something is unclear or missing (a name, a "
    "reason, the ending), fill it in the creator's own spirit. Keep the creator's best lines.\n")


PLAN_STATE = ("binaural", "folk_story", "brief", "outline", "outline_saved", "source_name", "idea_used", "own_kind", "trends", "category",
              "trend_used", "crossover", "milestone", "opening", "sequel_of",
              "case_no", "creator_story", "creator_true", "len_scale", "short_plan",
              "district", "district_votes", "viewer_names", "arc", "len_arm", "listener_score", "true_sources",
              "fresh", "style_pick", "discovery", "story_class")


def length_scale():
    """How many words to write for one minute of video - MEASURED on our own finished videos, not guessed.
    (With a fixed guess of 120 words a minute the slow, grave Gemini storyteller and the long chapters turned a
    22-minute plan into a ~40-minute video - twice the voice limit and far too long.) 1.0 = 120 words a minute."""
    try:
        if env("LENGTH_SCALE"):
            return max(0.3, min(1.3, float(env("LENGTH_SCALE"))))
        s = float(_jload(TTS_USAGE, {}).get("len_scale") or 0)
    except (TypeError, ValueError, AttributeError):
        s = 0
    # (0.6 = 72 words a minute: measured 11 Nov 2026 - the Gemini storyteller with his own pauses. The stories were
    # short because the writer delivered only 1000-1300 of the 1580 words asked for, see the chapters' minimum.)
    return s if 0.3 <= s <= 1.3 else 0.6


def learn_length(video_sec):
    """After a normal story fully in the Gemini voice: compare the real video length with the planned minutes
    and correct the words asked for next time - so the videos really are about LONG_MIN minutes long."""
    try:
        used = float(STATE.get("len_scale") or 0)
        if (not used or MOCK or not STATE.get("all_gemini") or STATE.get("chirp_used") or STATE.get("creator_story")
                or STATE.get("short_plan")
                or video_sec < 300 or LONG_MIN < 8):
            return
        ratio = (video_sec / 60.0) / LONG_MIN          # 1.0 = exactly the planned length
        ideal = used / ratio
        if STATE.get("story_words"):                   # better: the words really spoken per minute of this video
            ideal = float(STATE["story_words"]) / (video_sec / 60.0) / 120.0
        d = _jload(TTS_USAGE, {})
        if not isinstance(d, dict):
            d = {}
        try:
            old = float(d.get("len_scale") or used)
        except (TypeError, ValueError):
            old = used
        new = round(max(0.3, min(1.3, old + 0.7 * (ideal - old))), 3)
        d["len_scale"] = new
        d["len_seen"] = (list(d.get("len_seen") or []) + [round(ratio, 2)])[-8:]
        _jsave(TTS_USAGE, d)
        log(f"  video length {video_sec / 60:.1f} min for a {LONG_MIN:.0f}-minute plan -> next stories are written "
            f"with length factor {new} (was {old})")
        push_now([TTS_USAGE], "story length learned")
    except Exception as e:
        log("  length not learned:", str(e)[:100])


def choose_and_write(slot_hour, history):
    """Chooses today's story for this time (category, series part, idea, language ...) and writes it.
    Returns everything the video needs - so the story can also be written hours EARLIER (the morning run
    writes the afternoon and the night story, makes their teasers, and the later runs use these scripts)."""
    global FONT, VHS, LONG_MIN
    STATE["slot_hour"] = slot_hour
    if not os.environ.get("HORROR_MINUTES"):
        LONG_MIN = SLOT_MINUTES.get(slot_hour, LONG_MIN)
        if env("MODE") == "amavasya":                 # the monthly midnight special: a little shorter, so the
            LONG_MIN = 18.0                           # day's Gemini voice limit still covers the next videos
    cat = category_of(slot_hour)
    festival, special, extra_rules, viewer = None, "", "", None
    classic, plain_rules = None, ""
    shout_names, shout_ids = [], []
    lastp = extras.last_post(history)                # who answered the last video's question right?
    if lastp and not MOCK and not lastp.get("continues", lastp.get("part") == 1) and (lastp.get("mystery_answer") or lastp.get("hidden")):
        try:
            digit = lastp.get("mystery_answer") or lastp.get("hidden")
            shout_names, shout_ids = extras.winners(extras.post_comments(lastp.get("facebook"), lastp.get("youtube")),
                                                    digit=digit)
            log(f"Right answers to the last video: {len(shout_names)}")
        except Exception as e:
            log("  right-answer check skipped:", str(e)[:120])
    fest = extras.festival_today("horror") if slot_hour == EVENING else None
    if fest and any(h.get("festival") == fest[0] and
                    (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(h["date"])).total_seconds() < 20 * 3600
                    for h in history[-4:] if h.get("date")):
        fest = None
    # THE AMAVASYA SPECIAL IS THE 8 PM STORY of the new-moon night (no separate midnight video any more - your
    # wish of 8 Nov 2026: nobody needs it that late, and Gemini's voice is enough for the whole day)
    amavasya_tonight = False
    if slot_hour == EVENING and env("MODE") != "amavasya" and env("AMAVASYA_AT_8") != "0":
        try:
            amavasya_tonight = extras.is_amavasya_night(
                dt.datetime.now(extras.IST).replace(hour=23, minute=59, second=0, microsecond=0))
        except Exception:
            amavasya_tonight = False
    prev = None if (env("MODE") == "amavasya" or fest or amavasya_tonight) else extras.series_get(NEXT_PART, cat)
    info = HORROR_CATS[cat]
    lang = prev["lang"] if prev else pick_language(history)
    fmt = (prev or {}).get("fmt") or extras.weighted_choice(FORMATS, extras.weights(history, "format", FORMATS))
    part, total = 0, 1
    theme = ""
    if prev:                                         # the next part of this category's unfinished story
        part, total = int(prev.get("done", 1)) + 1, int(prev.get("total", 2))
        theme, special = prev.get("theme", ""), prev.get("special", "")
        log(f"Category {cat}: part {part} of {total} of '{prev.get('title')}' (part {part - 1} came on "
            f"{prev.get('updated', '')[:10]})")
    elif fest:
        festival, theme = fest[0], fest[1]
        log(f"Festival special: {festival}")
        if amavasya_tonight:                          # (Kali Puja falls on the Amavasya night itself)
            extra_rules += ("\nTONIGHT IS ALSO THE AMAVASYA (new-moon) NIGHT - the darkest night of the month: the "
                            "story happens on it.\n")
    elif env("MODE") == "amavasya" or amavasya_tonight:
        special = "amavasya"
        theme = random.choice(["the darkest Amavasya night in a village where no lamp may be lit",
                               "an Amavasya midnight ritual at the cremation ground that goes wrong",
                               "the Amavasya night when the dead come back to their old house",
                               "a lonely road on Amavasya night and the woman with a lantern"])
        log("Tonight is Amavasya: the 8 PM story is the Amavasya special")
        extra_rules += ("\nSPECIAL: this is our AMAVASYA NIGHT SPECIAL - tonight is the new-moon night. The story "
                        "happens on an Amavasya night and must be the scariest of the month.\n")
    else:
        special = info.get("special", "")
        if special == "notun":                       # v80: tonight one of our new series (they take turns)
            special = pick_new_series(history)
            log(f"Tonight's series: {NEW_SERIES[special]['bn']}")
        total = int(info.get("parts", 1))
        part = 1 if total > 1 else 0
        if special in NEW_SERIES:
            used_ = {str(h.get("theme", "")) for h in history}
            theme = trend_theme(special, lang, history) or random.choice(
                [x for x in NEW_SERIES[special]["themes"] if x not in used_] or NEW_SERIES[special]["themes"])
            fmt = NEW_SERIES[special]["fmt"]
        elif special == "classic":
            classic = pick_classic_any(history, lang)
            theme = f"the classic: {classic[4]}"
            plain_rules = extra_rules
            log(f"Famous writer's story: {classic[4]}")
        elif special == "karna":
            theme = "a new Karna Pishachini case"
            tr_ = trend_theme(cat, lang, history)     # v79: this week's most watched topic of this kind
            if tr_:
                theme = f"a new Karna Pishachini case - its topic: {tr_}"
            fmt = "Bapi tells his uncle Nilkantha's case, with real dialogue between the characters"
        elif special == "taranath":
            theme = random.choice(HORROR_CATS["gram"]["themes"] + HORROR_CATS["jayga"]["themes"])
            theme = trend_theme(cat, lang, history) or theme
            if env("MADHUSUNDARI") != "0" and not any(h.get("theme") == "madhusundari" for h in history):
                theme, total, part = "madhusundari", 2, 1    # the Madhusundari Devi special (2 parts), once
                log("Taranath special: Madhusundari Devi (part 1 of 2)")
            fmt = "Taranath Tantrik telling his own true experience to Kishori, in first person"
        elif special == "bhairab":
            theme = random.choice(HORROR_CATS["gram"]["themes"] + HORROR_CATS["shohor"]["themes"])
            theme = trend_theme(cat, lang, history) or theme
        else:
            mine = take_creator_story() if cat in ("gram", "shohor", "jayga", "sotti") + NEW_PLAIN else None
            if mine:
                STATE["creator_story"] = True
                STATE["creator_true"] = bool(mine.get("true", True))
                log(f"YOUR OWN STORY from Telegram is today's story ({len(mine['text'])} characters)")
            used = {str(h.get("theme", "")) for h in history[-80:]}
            pool = [t for t in info["themes"] if t not in used] or info["themes"]
            theme = random.choice(pool)
            folk_ = None
            if not mine and slot_hour == NOON and dt.datetime.now(extras.IST).weekday() == 6 and env("FOLK_EPISODE") != "0":
                try:                                 # v96 (H1): Sunday 2 PM - a listener's own legend
                    folk_ = folk_for_story()
                except Exception as e:
                    log("  listener's legend skipped:", str(e)[:100])
            idea = next_idea(history) if not mine and not folk_ and slot_hour == EVENING and cat in ("gram", "shohor", "jayga") + NEW_PLAIN else None
            if idea:                                 # our idea list comes first (used once each)
                theme = idea[0]
                STATE["idea_used"] = idea[0]
                log(f"Idea from the list: {theme}")
            # TREND STORY (v79: EVERY story): built on what is MOST WATCHED on YouTube this week in exactly this
            # story's kind (real YouTube search of the category, sorted by views) - our own new story, never a copy
            seq_ = None if (mine or idea or folk_ or cat == "sotti") else hit_for_sequel(history, lang)
            if seq_:                                 # v82: a story people loved comes back ('... ফিরে এল')
                theme = f"the SEQUEL of our hit story '{seq_.get('title')}'"
                STATE["sequel_of"] = seq_.get("slot") or seq_.get("title")
                extra_rules += sequel_rule(seq_, lang)
            req_ = None
            if not mine and not folk_ and not seq_ and slot_hour == EVENING and cat in ("gram", "shohor", "jayga") + NEW_PLAIN:
                try:                                 # v101: what viewers asked for in the comments
                    req_ = request_for_story()
                except Exception as e:
                    log("  viewers' request skipped:", str(e)[:100])
            if req_:
                theme = str(req_.get("topic_en") or theme)
                STATE["request_used"] = req_.get("topic_en")
                extra_rules += (f"\nVIEWERS ASKED FOR THIS: {req_.get('count')} of our listeners asked in the comments "
                                f"for a story about '{req_.get('topic_en')}'. The narrator's FIRST line says warmly that "
                                f"many of you asked for a story about {req_.get('topic_bn') or req_.get('topic_en')} - "
                                "here it is (no names of commenters).\n")
                log(f"Viewers' request: {req_.get('topic_en')} ({req_.get('count')} asked)")
            if not mine and not idea and not seq_ and not folk_ and not req_:
                theme = trend_theme(cat, lang, history) or theme
            if folk_:
                dn_ = DISTRICT[folk_["d"]][1] if folk_.get("d") in DISTRICT else ""
                theme = f"a listener's legend from {DISTRICT.get(folk_.get('d'), ('', '', 'Bengal'))[2]}: {folk_.get('t', '')}"
                STATE["folk_story"] = folk_.get("t")
                extra_rules += (f"\nLISTENERS' LEGEND (our Sunday special): build a full, original story on this folk "
                                f"legend that our listener {folk_.get('by') or 'a listener'} sent from {dn_}: "
                                f"<<<{folk_.get('s', '')}>>> Keep the legend's place and core, invent the people and "
                                "events (never a real person's name or address). The narrator's FIRST line thanks "
                                f"{folk_.get('by') or 'our listener'} from {dn_} for sending this legend of their area.\n")
                log(f"Sunday special: the listener's legend '{folk_.get('t')}' ({dn_}, from {folk_.get('by')})")
            if cat == "sotti" and not mine and not folk_:
                vs = []
                try:                                 # v76: the stories viewers TOLD us by voice on Telegram first
                    vs = extras.viewer_voice_stories(ASSETS, {h.get("viewer_story_id") for h in history})
                except Exception as e:
                    log("  viewer voice stories skipped:", str(e)[:120])
                try:
                    vs = vs or extras.viewer_stories(history, {h.get("viewer_story_id") for h in history})
                except Exception as e:
                    log("  viewer stories skipped:", str(e)[:120])
                if vs:
                    viewer = vs[0]
                    special = "viewer"
                    theme = "a viewer's own true experience"
                    extra_rules += (f"\nVIEWER'S STORY: build the story on this real experience sent by our viewer "
                                    f"{viewer['name'] or 'a viewer'}: <<<{viewer['text'][:1500]}>>> Keep its core events "
                                    "but dramatize it. Do NOT include any real address, phone number, full name or "
                                    "exact real place - change those. The narrator's FIRST line thanks "
                                    f"{viewer['name'] or 'our viewer'} for sending this experience.\n")
                    log(f"Viewer's story from {viewer['name']}")
            STATE["own_kind"] = not mine
            if mine:
                theme = "the creator's own story"
                extra_rules += CREATOR_RULE.format(text=mine["text"])
            elif (not folk_ and not viewer and not seq_ and not req_ and not idea
                  and str(slot_hour) in (env("DISCOVER_SLOTS") or "14,20").split(",")
                  and (disc_ := discover_topic(history, lang, cat, slot_hour))):
                # V8 AUTO_DISCOVER: the bot found today's subject itself (news / trends / Wikipedia / YouTube)
                theme, extra_rules = apply_discovery(disc_, extra_rules)
            elif (not folk_ and not viewer and not seq_ and env("TRUE_WEB") != "0"
                  and str(slot_hour) in (env("TRUE_WEB_SLOTS") or "14,20").split(",")):
                try:                                  # v115: no story from you -> a REAL reported one from the web
                    tw_ = true_web_story(history, lang)
                except Exception as e:
                    tw_ = None
                    log("  true story from the web skipped:", str(e)[:150])
                if tw_:
                    theme = f"a real reported haunting: {tw_.get('title_en') or tw_.get('place')}"
                    STATE["creator_true"] = True
                    STATE["true_sources"] = tw_.get("sources") or []
                    STATE["district"] = STATE.get("district") or tw_.get("district")
                    extra_rules += TRUE_WEB_RULE.format(place=tw_.get("place", ""), era=tw_.get("era", ""),
                                                        text=tw_.get("what_is_reported", ""))
    if env("RETENTION_RULE") != "0":                 # v86: people left in the first minute - keep them
        extra_rules += RETENTION_RULE
    now_ = dt.datetime.now(extras.IST)
    STATE.pop("binaural", None)
    if ((slot_hour == EVENING and now_.weekday() == int(env("BINAURAL_DAY") or 4) and now_.day <= 7
            and env("BINAURAL") != "0") or env("BINAURAL") == "1"):                # v96 (H2): once a month - the headphone (3D) episode
        STATE["binaural"] = True
        extra_rules += ("\n3D HEADPHONE EPISODE: this story is mixed for headphones - write it so sounds come from "
                        "around the listener: footsteps behind, a whisper close to one ear, a knock on the left, "
                        "something circling. Put these as sound cues in the scenes (never more than one at a time).\n")
        log("This is the month's 3D headphone episode")
    KHATA_HOLD.clear()
    try:                                             # v95: today's hidden clue of the weekly mystery
        if not special or special in NEW_SERIES:
            extra_rules += khata_rule(KHATA_HOLD)
    except Exception as e:
        log("  weekly mystery clue skipped:", str(e)[:100])
    try:                                             # v63: this week's district + viewers who asked to be in it
        extra_rules += weekly_district(cat, slot_hour, prev, fest, amavasya_tonight, special, history, lang)
        extra_rules += viewer_names_rule(cat, special, part, festival, history, lang)
    except Exception as e:
        log("  district / viewer names skipped:", str(e)[:120])
    if not MOCK:
        try:                                         # what people watch this week (also hashtags + search words)
            STATE["trends"] = STATE.get("trends") or extras.trending_topics("horror", lang, os.path.join(HERE, "assets"), cat)
        except Exception as e:
            log("  trends skipped:", str(e)[:100])
        try:                                         # title + thumbnail words in this week's winning style
            extra_rules += extras.trend_style_rule("horror", lang, os.path.join(HERE, "assets"))
        except Exception:
            pass
        try:                                         # v76: a subscriber milestone - the storyteller says thank you
            extra_rules += milestone_rule()
        except Exception:
            pass
        try:                                         # v77: what the growth monitor learned + the opening style
            coach = extras.coach_load(COACH_FILE)
            extra_rules += extras.coach_rule(coach, "horror")
            if env("DOCTOR") != "0":                 # owner 29 Nov: what our own numbers taught us
                import doctor
                extra_rules += doctor.rule(COACH_FILE)
            if not (part and part >= 2) and env("OPENING_TEST") != "0":
                op = extras.pick_opening(coach)
                STATE["opening"] = op
                extra_rules += "\nOPENING OF THIS STORY (we measure which opening keeps listeners) - " + extras.OPENINGS[op] + "\n"
                log(f"Opening style of this story: {op}")
        except Exception as e:
            log("  opening / coach rules skipped:", str(e)[:100])
        if STATE.get("own_kind") and STATE.get("trends"):
            extra_rules += ("\nTRENDING THIS WEEK (Bengali / Indian viewers are watching these - if one fits "
                            "today's category, build on it): " + " | ".join(STATE["trends"]) + "\n")
        try:                                         # what worked on our own page, and what viewers asked for
            extra_rules += extras.lessons_rule(extras.learn_lessons(history, "horror", lang, os.path.join(HERE, "assets")))
        except Exception as e:
            log("  lessons skipped:", str(e)[:100])
    extra_rules += bible_rule(special)                 # the series' character book and its past cases
    try:
        extra_rules += arc_rule(special, part, total, prev)
    except Exception as e:
        log("  series thread skipped:", str(e)[:100])
    if special == "karna":
        extra_rules += "\n" + karna_rule(history, lang)
    elif special == "taranath" and theme == "madhusundari":
        extra_rules += "\n" + MADHU_RULE.format(looks=json.dumps(TARANATH + MADHU_CAST, ensure_ascii=False)) + "\n"
    elif special == "taranath":
        extra_rules += "\n" + TARANATH_RULE.format(looks=json.dumps(TARANATH)) + "\n"
    elif special in NEW_SERIES:
        extra_rules += new_series_rule(special, history, lang)
    elif special == "bhairab":
        extra_rules += "\n" + BHAIRAB_RULE.format(looks=json.dumps(BHAIRAB)) + "\n"
        try:                                         # v76: once a month the two series meet - the 'মহা-কেস'
            extra_rules += crossover_rule(history, part, prev)
        except Exception as e:
            log("  crossover check skipped:", str(e)[:100])
    elif special == "classic" and classic:
        extra_rules += classic_rule(classic, lang)
    if not festival and special not in ("classic", "amavasya"):
        extra_rules += (f"\nTODAY'S PROGRAMME ({info['bn']}): {info['about']}. The story must clearly be this kind of "
                        "story - our listeners come at this time for exactly this.\n")
    if part >= 1 and total > 1:                      # a story told in parts, one part on each of its days
        extra_rules += (f"\nTHIS IS PART {part} OF {total} of ONE story (each part about {int(LONG_MIN)} minutes; the "
                        "next part comes on this category's next day). ")
        if part == 1:
            extra_rules += ("Tell only the FIRST part of the master outline's beats - the beginning and the rising "
                            "mystery - and stop at a big cliffhanger. Plant every clue now.\n")
        else:
            extra_rules += (f"Continue the SAME story - never a new case, never a restart. Begin with the narrator's "
                            f"short recap (3-4 lines, e.g. 'গত পর্বে আমরা দেখেছিলাম...') of exactly where part {part - 1} "
                            f"ended, then go on from that very moment. Story so far: {prev.get('summary', '')}\n"
                            f"The last lines of part {part - 1} were: {prev.get('last_lines', '')}\n"
                            f"Use EXACTLY these people (names, looks): {json.dumps(prev.get('characters'), ensure_ascii=False)[:3000]} "
                            f"and this place: {prev.get('setting', '')}. Keep every clue, promise and fact consistent. "
                            + ("This is the FINAL part: the mystery is solved completely - but ONLY in its last "
                               "chapter (the climax and the explanation come at the end, never at the start).\n"
                               if part >= total else
                               "End again on a cliffhanger.\n"))
    if prev and prev.get("outline"):
        STATE["outline_saved"] = prev["outline"]
    day, month, moon, belief = tonight()
    if moon.startswith("AMAVASYA") and not special and not festival and not part and slot_hour == EVENING:
        theme = random.choice(["the darkest Amavasya night in a village where no lamp may be lit",
                               "an Amavasya midnight ritual at the cremation ground that goes wrong",
                               "the Amavasya night when the dead come back to their old house",
                               "a lonely road on Amavasya night and the woman with a lantern"])
        log("Tonight is Amavasya: the story is an Amavasya story")
    if special != "classic":                         # the story fits TODAY
        extra_rules += (f"\nTODAY (let the story fit this very day / night): "
                        f"{dt.datetime.now(extras.IST).strftime('%d %B')}, {belief}; the Bengali month of "
                        f"{month}{'; ' + moon if moon else ''}. The story happens in this season and uses the beliefs "
                        "that belong to it (naturally, never forced).\n")
        log(f"Today: {belief} | {month}" + (f" | {moon}" if moon else ""))
    wx = extras.weather_now(lang) if not MOCK else None
    if wx and special != "classic":
        extra_rules += f"\nTODAY'S REAL WEATHER: {wx}. Set the story in this weather and let the listener feel it.\n"
        log("Weather:", wx)
    STATE["category"] = cat
    log(f"Programme: {SHOW_NAME['bn'][slot_hour] if slot_hour in SLOTS else ''} - {info['bn']}")
    L = LANGS[lang]
    FONT = find_font(lang)
    VHS = "first person" in str(fmt) and special not in ("taranath", "classic")   # found-footage look for modern "I lived it" stories
    log(f"Language: {L['name']} | Idea: {theme} | Style: {fmt}" + (f" | SERIES part {part}" if part else ""))

    if special != "classic":
        extra_rules += MASTER_STYLE
    extra_rules += taste_rule()                        # v115: your taste
    extra_rules += style_rule(theme, cat)              # v117 / V8: built like the best-fitting recording you gave
    STATE.pop("fresh_rule", None)
    if special not in ("classic",) and env("FRESH_BRIEF") != "0" and not STATE.get("creator_story"):
        try:                                          # v116: this story's own devices and details
            fresh_brief(history, lang)
            extra_rules += STATE.get("fresh_rule", "")    # (the plan, the writer and the editor all see it)
            extra_rules += universe_rule(history, cat, special)   # 30 Nov 2026: our own story world
            if not special and STATE.get("fresh"):
                fmt = STATE["fresh"]["telling"]           # (the way of telling turns too)
        except Exception as e:
            log("  fresh brief skipped:", str(e)[:120])
    wish_ = "" if MOCK else user_wish(slot_hour)
    if wish_:                                         # v109: you asked for a different story
        extra_rules += ("\nTHE OWNER OF THE CHANNEL REJECTED THE STORY WRITTEN BEFORE FOR THIS TIME. Write a completely "
                        f"different, much better story. His wish (follow it): {wish_}\n")
        log(f"  your wish for this story: {wish_}")
    if special == "karna":
        subject, ck = ("Karna Pishachini (কর্ণপিশাচিনী) in Bengali and Indian tantric belief: the yogini, her sadhana, "
                       "her nature, look and rules"), "karna_pishachini"
    elif special == "classic" and classic:
        subject, ck = f"the published story {classic[4]}", f"classic_{classic[0]}"
    else:
        subject, ck = f"{theme} (with the folk ghost or belief it is about)", None
    if theme == "madhusundari":
        subject, ck = ("the yogini (যোগিনী) in Bengali tantric belief: what yoginis are, how they are said to appear to a "
                       "sadhak, their nature, their dangers and the old warnings about them"), "yogini"
    # (old versions saved part 2 pre-written in ONE go - it did not follow the chapter plan: never used now)
    has_script = env("USE_SAVED_PARTS") == "1" and bool(((prev or {}).get("scripts") or {}).get(str(part)))
    brief = ""
    if not has_script and part <= 1 and special in ("", "taranath", "bhairab", "amavasya", None) and not viewer \
            and theme != "madhusundari" and not STATE.get("creator_story"):
        src_name, src = find_source_story(theme, history)   # a big frightening story from the internet as the base
        if src:
            STATE["source_name"] = src_name
            brief = src
            extra_rules += ("\nSOURCE STORY (found on the internet - BUILD TODAY'S STORY ON IT): keep its core people, "
                            "events, horror and ending, but make it MORE REALISTIC (a believable Bengal / India setting, "
                            "real everyday detail, people who act like real people, every event with a cause) and "
                            "SCARIER; fill every gap so the story is complete from its real beginning to its end. "
                            "Tell it in your own words (never copy sentences).\n" + src + "\n")
    if not has_script and not brief:
        brief = research_brief(subject, ck)
    STATE["brief"] = brief
    if brief and not STATE.get("source_name"):
        extra_rules += ("\nRESEARCH BRIEF (true facts we looked up before writing - FOLLOW THEM EXACTLY; never "
                        "contradict them):\n" + brief + "\n")
    saved = ((prev or {}).get("scripts") or {}).get(str(part)) if part >= 2 and has_script else None
    from_saved_ = bool(saved)
    if saved:                                        # this part was written together with part 1: use it as is
        SCRIPTS.update({k: v for k, v in (prev.get("scripts") or {}).items() if int(k) > part})
        log(f"Series part {part}: using the script written with part 1")
    outline = STATE.get("outline_saved", "") if part >= 2 else ""
    if outline:                                      # the plan of the WHOLE series, made on part 1's day
        extra_rules += ("\nMASTER OUTLINE of the whole series (this part tells its own share of the beats, in order, "
                        "continuing exactly where the last part stopped):\n" + outline + "\n")
    if not saved and special != "classic" and part <= 1:
        outline = plan_story(lang, theme, extra_rules, fmt, parts=total)
        if outline:
            extra_rules += ("\nMASTER OUTLINE (planned and checked by our script doctor - FOLLOW IT EXACTLY, beat by "
                            "beat; every beat becomes one scene or more; keep every name, decision and follow-up. In a series of 2-3 "
                            "parts each part tells only its own share of the beats in order - part 1 up to the big "
                            "cliffhanger):\n"
                            + outline + "\n")
    STATE["outline"] = outline
    try:
        if saved:
            raise _Saved()
        story = write_long_story(lang, theme, history, fmt, extra_rules, classic=special == "classic",
                                 ending="cliffhanger" if part and part < total else "resolve",
                                 opening="recap" if part >= 2 else "start", part=part)
        saved = story                                # already checked chapter by chapter by the editor
    except _Saved:
        story = saved
    except ClassicUnknown:                           # the model does not know that classic well: our own story
        log("  the classic is not remembered well enough - writing our own story instead")
        special, classic, theme = None, None, pick_theme(history)
        extra_rules = plain_rules + MASTER_STYLE
        story = write_long_story(lang, theme, history, fmt, extra_rules)
        saved = story
    if not saved:
        story = edit_story(story, lang, classic=special == "classic", brief=STATE.get("brief", ""),
                           outline=STATE.get("outline", ""))
    team = STATE.setdefault("team", {})
    if env("REPEAT_CHECK") != "0":
        try:                                          # v113: the same thing never said twice, also in other words
            team["repeat"] = repeat_idea_check(story, lang)
        except Exception as e:
            log("  repeat check skipped:", str(e)[:150])
    if env("END_TRIM") != "0":
        try:                                          # v113: nothing after the story's real ending
            team["end"] = trim_after_ending(story, lang)
        except Exception as e:
            log("  ending trim skipped:", str(e)[:150])
    if special != "classic" and env("LISTENER_JUDGE") != "0":
        try:                                          # v109: a strict listener scores it - a weak story is mended
            team["judge"] = listener_judge(story, lang)
        except Exception as e:
            log("  listener check skipped:", str(e)[:150])
    if STATE.get("creator_true"):                      # 'সত্য ঘটনা অবলম্বনে' everywhere
        extras.mark_true_story(story, lang)
    team["honest"] = honest_meta(story, lang)          # v112: no title / thumbnail word that the video does not hold
    try:                                              # v116: what each member of the team did (to you on Telegram)
        team_report(story, slot_hour)
    except Exception as e:
        log("  team report skipped:", str(e)[:100])
    if STATE.get("true_sources"):                     # v115: where the true account comes from
        src_ = "\n".join(f"• {s_.get('title') or s_.get('url')}: {s_.get('url')}" for s_ in STATE["true_sources"][:4])
        if STATE.get("story_class") == "inspired":    # V8: one checked source = inspired by it, never 'true'
            story["description"] = (str(story.get("description") or "").rstrip()
                                    + ("\n\n📰 ঘটনা থেকে অনুপ্রাণিত কাল্পনিক কাহিনি - যে বিবরণ থেকে অনুপ্রেরণা:\n"
                                       if lang == "bn" else "\n\n📰 A fictional story inspired by this account:\n") + src_)
        else:
            story["description"] = (str(story.get("description") or "").rstrip()
                                    + ("\n\n📰 যে সত্যি ঘটনার উপর এই গল্প (চরিত্রগুলো কাল্পনিক) - সূত্র:\n" if lang == "bn" else
                                       "\n\n📰 Based on these real accounts (the characters are invented):\n") + src_)
    if "khata_clue" in KHATA_HOLD and isinstance(story, dict) and not from_saved_:   # v95: the hidden clue goes with the story
        story["khata_clue"] = KHATA_HOLD["khata_clue"]
    plan = {k: v for k, v in locals().items() if k in ('cat', 'classic', 'festival', 'fmt', 'lang', 'outline', 'part', 'prev', 'shout_ids', 'shout_names', 'special', 'story', 'theme', 'total', 'viewer')}
    plan["state"] = {k: STATE[k] for k in PLAN_STATE if k in STATE}
    plan["scripts"], plan["vhs"], plan["long_min"], plan["slot_hour"] = dict(SCRIPTS), VHS, LONG_MIN, slot_hour
    return plan



# ===================== v63: SIX NEW FEATURES (9 Nov 2026) =====================
# 1) "ভূতের অভিধান": every Thursday a short video about ONE ghost of Bengali folk belief (Reel + Short)
# 2) "আপনাদের ভোটে এ সপ্তাহের জেলা": Tuesday's 2 PM village story happens in the district our viewers named most
# 3) "বাংলার ভূতের মানচিত্র": every story becomes a pin on a free map website (docs/ folder; the workflow publishes it
#    on GitHub Pages at .../map/ - the main address stays the privacy page)
# 4) "রাতভর ভূতের গল্প": first Sunday of the month - the month's best stories as one 2-3 hour video
# 5) viewers who ASK for it (#আমার_নাম) get a small, kind side character with their first name
# 6) the storyteller's own sign-off at the end of every story (L["outro"])
UNIQ = {
    "bn": {"district_vote": "আপনাদের ভোটে এ সপ্তাহের জেলা: {d}।",
           "district_week": "এ সপ্তাহের জেলা: {d}।",
           "district_top": "📍 {line}",
           "district_invite": ("📍 আপনার জেলায় কোন ভূতের লোককথা শোনা যায়? জেলার নাম আর লোককথাটা লিখে জানান - "
                               "যে জেলার নাম সবচেয়ে বেশি আসবে, পরের {day} দুপুরের গ্রামের গল্প হবে সেই জেলায়।"),
           "names_thanks": "💐 এই গল্পে আমাদের দর্শকদের নামে চরিত্র: {names}",
           "names_invite": ("✍️ গল্পে নিজের নাম চান? কমেন্টে লিখুন #আমার_নাম - পরের কোনো গল্পে একটা ভালো "
                            "চরিত্র হবে আপনার নামে (শুধু নামের প্রথম অংশ)।"),
           "names_reply": "💐 আজকের গল্পে আপনার নামে একটা চরিত্র আছে! শুনে দেখুন:",
           "map_line": "🗺️ বাংলার ভূতের মানচিত্র - আপনার জেলার গল্প খুঁজুন: {url}",
           "dict_title": "ভূতের অভিধান পর্ব {n}: {name} কে? 👻",
           "dict_band": "ভূতের অভিধান · পর্ব {n}",
           "dict_tagline": "বাংলার লোকবিশ্বাস",
           "dict_hook": "{name} কে?",
           "dict_playlist": "ভূতের অভিধান | Bengali Ghost Encyclopedia",
           "dict_desc": "লোকবিশ্বাসে {name}: {summary}\n\nবাংলার প্রতিটা ভূতের কথা - প্রতি বৃহস্পতিবার একটা করে। 👻",
           "marathon_title": "রাতভর ভূতের গল্প 🌙 মাসের সেরা {n}টা গল্প একসাথে | {h}",
           "marathon_thumb": "রাতভর ভূতের গল্প",
           "marathon_intro": "মাসের সবচেয়ে বেশি শোনা গল্পগুলো একটানা - আলো নিভিয়ে, হেডফোনে শুনুন। 🌙",
           "marathon_playlist": "রাতভর ভূতের গল্প | Bengali Horror Marathon",
           "hours": "{h} ঘণ্টা", "hours_min": "{h} ঘণ্টা {m} মিনিট"},
    "hi": {"district_vote": "आपके वोट से इस हफ़्ते का ज़िला: {d}।",
           "district_week": "इस हफ़्ते का ज़िला: {d}।",
           "district_top": "📍 {line}",
           "district_invite": ("📍 बंगाल के किस ज़िले की भूतिया लोककथा सुननी है? ज़िले का नाम और वहाँ की लोककथा "
                               "लिखकर बताइए - जिस ज़िले का नाम सबसे ज़्यादा आएगा, अगले {day} दोपहर की गाँव की कहानी "
                               "वहीं की होगी।"),
           "names_thanks": "💐 इस कहानी में हमारे दर्शकों के नाम के किरदार: {names}",
           "names_invite": ("✍️ कहानी में अपना नाम चाहिए? कमेंट में लिखिए #मेरा_नाम - अगली किसी कहानी में एक "
                            "अच्छा किरदार आपके नाम का होगा (सिर्फ़ पहला नाम)।"),
           "names_reply": "💐 आज की कहानी में आपके नाम का एक किरदार है! सुनिए:",
           "map_line": "🗺️ भूतिया कहानियों का नक्शा: {url}",
           "dict_title": "भूतों का शब्दकोश भाग {n}: {name} कौन है? 👻",
           "dict_band": "भूतों का शब्दकोश · भाग {n}",
           "dict_tagline": "बंगाल की लोक-मान्यता",
           "dict_hook": "{name} कौन है?",
           "dict_playlist": "भूतों का शब्दकोश | Ghost Encyclopedia",
           "dict_desc": "लोक-मान्यता में {name}: {summary}\n\nहर गुरुवार एक भूत की कहानी। 👻",
           "marathon_title": "रात भर भूतिया कहानियाँ 🌙 महीने की {n} सबसे अच्छी कहानियाँ | {h}",
           "marathon_thumb": "रात भर डर",
           "marathon_intro": "महीने की सबसे ज़्यादा सुनी गई कहानियाँ एक साथ - बत्ती बुझाइए, हेडफ़ोन लगाइए। 🌙",
           "marathon_playlist": "रात भर भूतिया कहानियाँ | Horror Marathon",
           "hours": "{h} घंटे", "hours_min": "{h} घंटे {m} मिनट"},
}

# the 23 districts of West Bengal: key, Bengali, English, latitude, longitude (district town), other names
# (no short or everyday words as other names - 'বেহালা' is also a violin, 'আমতা আমতা' means hesitating)
WB_DISTRICTS = [
    ("kolkata", "কলকাতা", "Kolkata", 22.5726, 88.3639, ["calcutta", "শ্যামবাজার", "টালিগঞ্জ", "tollygunge", "কলেজ স্ট্রিট",
                                                        "college street", "বাগবাজার", "bagbazar", "ধর্মতলা", "esplanade"]),
    ("howrah", "হাওড়া", "Howrah", 22.5958, 88.2636, ["উলুবেড়িয়া", "uluberia", "বাগনান", "bagnan", "শিবপুর", "shibpur"]),
    ("n24", "উত্তর ২৪ পরগনা", "North 24 Parganas", 22.7248, 88.4789,
     ["উত্তর চব্বিশ পরগনা", "north 24 parganas", "north 24 pgs", "বারাসত", "barasat", "সল্টলেক", "salt lake", "বনগাঁ",
      "bongaon", "বারাকপুর", "barrackpore", "বসিরহাট", "basirhat", "দমদম", "dum dum", "dumdum", "নিউটাউন", "new town",
      "হাবড়া", "habra", "ব্যারাকপুর"]),
    ("s24", "দক্ষিণ ২৪ পরগনা", "South 24 Parganas", 22.1600, 88.4300,
     ["দক্ষিণ চব্বিশ পরগনা", "south 24 parganas", "south 24 pgs", "সুন্দরবন", "sundarban", "ডায়মন্ড হারবার",
      "diamond harbour", "diamond harbor", "কাকদ্বীপ", "kakdwip", "সাগরদ্বীপ", "sagar island", "গঙ্গাসাগর", "gangasagar",
      "গোসাবা", "gosaba", "ক্যানিং", "বারুইপুর", "baruipur", "বকখালি", "bakkhali"]),
    ("hooghly", "হুগলি", "Hooghly", 22.8960, 88.2460, ["হুগলী", "hugli", "চুঁচুড়া", "chinsurah", "চন্দননগর", "chandannagar",
                                                      "শ্রীরামপুর", "serampore", "ব্যান্ডেল", "bandel", "আরামবাগ", "arambagh",
                                                      "তারকেশ্বর", "tarakeswar"]),
    ("bardhaman_p", "পূর্ব বর্ধমান", "Purba Bardhaman", 23.2324, 87.8615,
     ["purba bardhaman", "purba burdwan", "বর্ধমান", "burdwan", "bardhaman", "কালনা", "kalna", "কাটোয়া", "katwa",
      "মেমারি", "memari"]),
    ("bardhaman_w", "পশ্চিম বর্ধমান", "Paschim Bardhaman", 23.6739, 86.9524,
     ["paschim bardhaman", "paschim burdwan", "আসানসোল", "asansol", "দুর্গাপুর", "durgapur", "রানিগঞ্জ", "raniganj"]),
    ("nadia", "নদিয়া", "Nadia", 23.4058, 88.4900, ["নদীয়া", "কৃষ্ণনগর", "krishnanagar", "নবদ্বীপ", "nabadwip", "মায়াপুর",
                                                "mayapur", "রানাঘাট", "ranaghat", "শান্তিপুর", "shantipur", "কল্যাণী",
                                                "kalyani", "জলঙ্গি", "jalangi"]),
    ("murshidabad", "মুর্শিদাবাদ", "Murshidabad", 24.1000, 88.2500,
     ["বহরমপুর", "baharampur", "berhampore", "লালবাগ", "lalbag", "জিয়াগঞ্জ", "jiaganj", "জঙ্গিপুর", "jangipur"]),
    ("birbhum", "বীরভূম", "Birbhum", 23.9000, 87.5300, ["সিউড়ি", "siuri", "শান্তিনিকেতন", "santiniketan", "shantiniketan",
                                                     "বোলপুর", "bolpur", "তারাপীঠ", "tarapith", "রামপুরহাট", "rampurhat"]),
    ("bankura", "বাঁকুড়া", "Bankura", 23.2324, 87.0716, ["বিষ্ণুপুর", "bishnupur", "মুকুটমণিপুর", "mukutmanipur",
                                                       "শুশুনিয়া", "susunia"]),
    ("purulia", "পুরুলিয়া", "Purulia", 23.3320, 86.3650, ["অযোধ্যা পাহাড়", "ajodhya hill", "ayodhya hill", "বেগুনকোদর",
                                                        "begunkodor", "জয়চণ্ডী", "joychandi", "বাঘমুন্ডি", "baghmundi"]),
    ("medinipur_w", "পশ্চিম মেদিনীপুর", "Paschim Medinipur", 22.4250, 87.3199,
     ["paschim medinipur", "west midnapore", "মেদিনীপুর", "midnapore", "medinipur", "খড়গপুর", "kharagpur", "ঘাটাল",
      "ghatal", "গড়বেতা", "garbeta"]),
    ("medinipur_e", "পূর্ব মেদিনীপুর", "Purba Medinipur", 22.3000, 87.9200,
     ["purba medinipur", "east midnapore", "তমলুক", "tamluk", "দিঘা", "digha", "কাঁথি", "contai", "হলদিয়া", "haldia",
      "মন্দারমণি", "mandarmani"]),
    ("jhargram", "ঝাড়গ্রাম", "Jhargram", 22.4550, 86.9974, ["বেলপাহাড়ি", "belpahari", "কাঁকড়াঝোর", "kankrajhore"]),
    ("malda", "মালদা", "Malda", 25.0108, 88.1411, ["মালদহ", "maldah", "ইংরেজবাজার", "english bazar", "পাণ্ডুয়া",
                                                "pandua"]),
    ("dinajpur_n", "উত্তর দিনাজপুর", "Uttar Dinajpur", 25.6200, 88.1200, ["uttar dinajpur", "north dinajpur", "রায়গঞ্জ",
                                                                         "raiganj", "ইসলামপুর", "islampur"]),
    ("dinajpur_s", "দক্ষিণ দিনাজপুর", "Dakshin Dinajpur", 25.2200, 88.7700, ["dakshin dinajpur", "south dinajpur",
                                                                            "বালুরঘাট", "balurghat", "গঙ্গারামপুর",
                                                                            "gangarampur"]),
    ("jalpaiguri", "জলপাইগুড়ি", "Jalpaiguri", 26.5167, 88.7333, ["ডুয়ার্স", "dooars", "duars", "মালবাজার", "malbazar",
                                                              "লাটাগুড়ি", "lataguri", "গরুমারা", "gorumara"]),
    ("alipurduar", "আলিপুরদুয়ার", "Alipurduar", 26.4830, 89.5220, ["জলদাপাড়া", "jaldapara", "বক্সা", "buxa"]),
    ("coochbehar", "কোচবিহার", "Cooch Behar", 26.3240, 89.4510, ["koch bihar", "coochbehar", "দিনহাটা", "dinhata"]),
    ("darjeeling", "দার্জিলিং", "Darjeeling", 27.0410, 88.2663, ["শিলিগুড়ি", "siliguri", "কার্শিয়াং", "kurseong",
                                                             "মিরিক", "mirik", "ডাওহিল", "dow hill"]),
    ("kalimpong", "কালিম্পং", "Kalimpong", 27.0594, 88.4695, ["লোলেগাঁও", "lolegaon"]),
]
DISTRICT = {d[0]: d for d in WB_DISTRICTS}
DISTRICT_HI = {"kolkata": "कोलकाता", "howrah": "हावड़ा", "n24": "उत्तर 24 परगना", "s24": "दक्षिण 24 परगना",
               "hooghly": "हुगली", "bardhaman_p": "पूर्व बर्धमान", "bardhaman_w": "पश्चिम बर्धमान", "nadia": "नदिया",
               "murshidabad": "मुर्शिदाबाद", "birbhum": "बीरभूम", "bankura": "बांकुड़ा", "purulia": "पुरुलिया",
               "medinipur_w": "पश्चिम मेदिनीपुर", "medinipur_e": "पूर्व मेदिनीपुर", "jhargram": "झाड़ग्राम",
               "malda": "मालदा", "dinajpur_n": "उत्तर दिनाजपुर", "dinajpur_s": "दक्षिण दिनाजपुर",
               "jalpaiguri": "जलपाईगुड़ी", "alipurduar": "अलीपुरद्वार", "coochbehar": "कूचबिहार",
               "darjeeling": "दार्जिलिंग", "kalimpong": "कालिम्पोंग"}
_BN_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def district_name(key, lang):
    return DISTRICT_HI.get(key, DISTRICT[key][2]) if lang == "hi" else DISTRICT[key][1]


def district_day():
    try:
        return max(0, min(6, int(env("DISTRICT_DAY") or 1)))     # 1 = Tuesday (2 PM: the village story)
    except ValueError:
        return 1


def district_hits(text):
    """{district key: how often it is named} in a text - Bengali, Hindi or English, towns included. Longer names
    are found first and taken out, so 'পশ্চিম বর্ধমান' is never also counted as 'বর্ধমান'."""
    t = " " + str(text or "").lower().translate(_BN_DIG) + " "
    pairs = []
    for key, bn, en, _la, _lo, aka in WB_DISTRICTS:
        for w in [bn, en.lower(), DISTRICT_HI.get(key, "")] + [a.lower() for a in aka]:
            if w:
                pairs.append((w.translate(_BN_DIG), key))
    pairs.sort(key=lambda p: -len(p[0]))
    out = {}
    for w, key in pairs:
        if w.isascii():                              # English: whole words only ('suri' is not in 'surinder'),
            end = r"(?:r|er|e|te|y|ey|tei|rei)?" if len(w) >= 5 else ""     # Banglish endings: 'puruliar'
            rx = re.compile(r"(?<![a-z])" + re.escape(w) + end + r"(?![a-z])")
        else:                                        # Bengali / Hindi: the word may carry an ending ('পুরুলিয়ার')
            rx = re.compile(r"(?<![ঀ-৿ऀ-ॿ])" + re.escape(w))
        n = len(rx.findall(t))
        if n:
            out[key] = out.get(key, 0) + n
            t = rx.sub(" ", t)
    return out


def story_district(story):
    """Which district of West Bengal this story happens in (for its pin on the map), or None."""
    text = " ".join([str(story.get("setting", "")), str(story.get("title", "")), str(story.get("description", ""))]
                    + [str(sc.get("place", "")) for sc in story.get("scenes") or [] if isinstance(sc, dict)])
    hits = district_hits(text)
    if hits:
        return max(hits, key=hits.get)
    key = env("GEMINI_API_KEY")
    if not key or MOCK:
        return None
    ask = ("In which district of West Bengal (India) does this story happen? Answer with ONLY one of these keys, "
           "or the word none if it is not clearly in West Bengal: " + ", ".join(d[0] for d in WB_DISTRICTS)
           + "\nSTORY: " + text[:1500])
    for model in extras.helper_models(key)[:3]:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": ask}]}],
                                    "generationConfig": {"temperature": 0}}, timeout=60)
            if r.ok:
                ans = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip().lower().strip(" .'\"`")
                return ans if ans in DISTRICT else None
        except Exception:
            continue
    return None


def _age_days(h):
    try:
        t = dt.datetime.fromisoformat(str(h.get("date")))
        return (dt.datetime.now(dt.timezone.utc) - t.replace(tzinfo=t.tzinfo or dt.timezone.utc)).total_seconds() / 86400
    except Exception:
        return 999


def voted_district(history):
    """This week's district: the one our viewers named most in the last week's comments (one vote per person
    and district; not one of the last four weeks' districts; Kolkata has the city stories). No votes yet: the
    next district in turn, said honestly ('এ সপ্তাহের জেলা'). Returns (key, votes)."""
    recent = [h.get("district_week") for h in history if h.get("district_week")][-4:]
    votes, seen = {}, set()
    if not MOCK:
        for h in history[-24:]:
            if not (h.get("facebook") or h.get("youtube")) or _age_days(h) > 8:
                continue
            try:
                for c in extras.post_comments(h.get("facebook"), h.get("youtube")):
                    who = str(c.get("name") or c.get("id") or "").lower()
                    for k in district_hits(c.get("text", "")):
                        if (who, k) not in seen:
                            seen.add((who, k))
                            votes[k] = votes.get(k, 0) + 1
            except Exception:
                pass
    ranked = sorted((k for k in votes if k not in recent and k != "kolkata"), key=lambda k: -votes[k])
    if ranked:
        return ranked[0], votes[ranked[0]]
    order = [d[0] for d in WB_DISTRICTS if d[0] != "kolkata"]
    used = [h.get("district_week") for h in history if h.get("district_week")]
    left = [k for k in order if k not in used[-(len(order) - 1):]] or order
    return left[0], 0


def weekly_district(cat, slot_hour, prev, fest, amavasya, special, history, lang):
    """Tuesday 2 PM (the village story): the story happens in this week's district. Returns the writer's rule."""
    if (env("DISTRICT_VOTE") == "0" or lang != "bn" or cat != "gram" or slot_hour != NOON or prev or fest
            or amavasya or special or STATE.get("creator_story")
            or dt.datetime.now(extras.IST).weekday() != district_day()):
        return ""
    key, votes = voted_district(history)
    STATE["district"], STATE["district_votes"] = key, votes
    d = DISTRICT[key]
    log(f"This week's district: {d[2]} ({votes} viewers asked for it)" if votes else
        f"This week's district (in turn - no viewer named one yet): {d[2]}")
    return (f"\nTHIS WEEK'S DISTRICT ({'chosen by our viewers' if votes else 'our district of the week'}): the "
            f"story happens in a village of {d[2]} district, West Bengal ({d[1]}) - even if a source story below "
            "is set elsewhere, move it there. Give it that district's real character: its land and rivers, crops and "
            "trades, local food and festivals, a touch of the local way of speaking and the folk beliefs told there "
            "(only true facts, never invented ones). The village and every person in it are invented - no real "
            "person's name or address. Name the district early in the story, naturally.\n")


def district_line(lang):
    """Said right after the story's name in the video, e.g. 'আপনাদের ভোটে এ সপ্তাহের জেলা: পুরুলিয়া।'"""
    key = STATE.get("district")
    if not key or key not in DISTRICT:
        return ""
    U = UNIQ.get(lang, UNIQ["bn"])
    return (U["district_vote"] if STATE.get("district_votes") else U["district_week"]).format(d=district_name(key, lang))


# ----------------------------------------------------------------- 5) viewers who asked to be in a story
NAME_TAGS = ("#আমার_নাম", "#আমারনাম", "#আমার নাম", "#amar_naam", "#amarnaam", "#amar_nam", "#मेरा_नाम", "#मेरानाम",
             "#mera_naam", "#meranaam")
_SCRIPT = {"bn": "ঀ-৿", "hi": "ऀ-ॿ"}


def optin_names(history, n=2):
    """First names of viewers who ASKED to be in a story (a comment with #আমার_নাম in the last days) - never
    anyone else, and nobody twice within about two weeks. [(first name, comment id, 'fb'/'yt')]"""
    used = {str(x[0] if isinstance(x, (list, tuple)) else x).lower()
            for h in history[-30:] for x in (h.get("viewer_names") or [])}
    if MOCK:                                         # (tests: names from TEST_VIEWER_NAMES)
        return [(x.strip(), "", "") for x in env("TEST_VIEWER_NAMES").split(",")
                if x.strip() and x.strip().lower() not in used][:n]
    page = " ".join(env(k) for k in ("PAGE_NAME_BN", "PAGE_NAME_HI", "PAGE_NAME")).lower()
    out = []
    for h in reversed(history[-8:]):
        if not (h.get("facebook") or h.get("youtube")) or _age_days(h) > 5:
            continue
        try:
            for c in extras.post_comments(h.get("facebook"), h.get("youtube")):
                low = str(c.get("text", "")).lower()
                if not any(tg in low for tg in NAME_TAGS) or "পরের কোনো গল্পে" in low or "अगली किसी कहानी" in low:
                    continue                          # (never our own invitation text)
                first = re.sub(r"[^A-Za-zঀ-৿ऀ-ॿ]", "", str(c.get("name") or ""))
                if re.match(r"(?i)^user", first) and re.search(r"\d", str(c.get("name") or "")):
                    continue                          # (YouTube's automatic '@user-1a2b3c' names)
                if (2 <= len(first) <= 14 and first.lower() not in page and first.lower() not in used
                        and first.lower() not in {o[0].lower() for o in out}):
                    out.append((first, str(c.get("id") or ""), str(c.get("src") or "")))
        except Exception:
            pass
        if len(out) >= n:
            break
    return out[:n]


def local_names(names, lang):
    """The names written in the story's own script (Bengali / Devanagari), as the writer must use them:
    [[name as the viewer wrote it, name in the story, comment id, src]]"""
    rng = _SCRIPT.get(lang, _SCRIPT["bn"])
    done, todo = [], []
    for nm, cid, src in names:
        if re.fullmatch(f"[{rng}]+", nm):
            done.append([nm, nm, cid, src])
        else:
            todo.append((nm, cid, src))
    key = env("GEMINI_API_KEY")
    if todo and key and not MOCK:
        ask = (f"These are viewers' names from YouTube / Facebook. For each one: if it is a real person's first name, "
               f"write that first name in {'Bengali' if lang == 'bn' else 'Hindi (Devanagari)'} script exactly as it "
               "is pronounced (a first name joined to a surname, like 'sumonkumar', gives only the first name). If it is "
               "NOT a real first name (a nickname, a handle, a brand, a word, random letters, anything rude), give an "
               "empty string. Answer ONLY a JSON list of strings, same order: "
               + json.dumps([t[0] for t in todo], ensure_ascii=False))
        for model in extras.helper_models(key)[:3]:
            try:
                r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                                  json={"contents": [{"parts": [{"text": ask}]}],
                                        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}},
                                  timeout=60)
                if r.ok:
                    got = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                    if isinstance(got, list) and len(got) == len(todo):
                        for (nm, cid, src), loc in zip(todo, got):
                            loc = str(loc).strip()
                            if loc and re.fullmatch(f"[{rng}]+", loc) and len(loc) <= 14:
                                done.append([nm, loc, cid, src])
                            elif not loc:
                                log(f"  '{nm}' does not look like a first name - left out")
                        break
            except Exception:
                continue
    elif todo and MOCK:
        done += [[nm, nm, cid, src] for nm, cid, src in todo]
    return done


def viewer_names_rule(cat, special, part, festival, history, lang):
    """The writer's rule that gives viewers who asked for it a small, kind part in today's story."""
    if (env("VIEWER_NAMES") == "0" or not STATE.get("own_kind") or special or festival or part > 1
            or cat not in ("gram", "shohor", "jayga")):
        return ""
    pairs = local_names(optin_names(history), lang)
    if not pairs:
        return ""
    STATE["viewer_names"] = pairs
    log("Viewers who asked to be in a story: " + ", ".join(f"{p[0]} ({p[1]})" for p in pairs))
    shown = ", ".join(p[1] for p in pairs)
    return (f"\nOUR VIEWERS IN THE STORY: these viewers asked to be in one of our stories - use exactly these first "
            f"names, written exactly like this: {shown}. Give each ONE small, KIND side role (a helpful neighbour, the "
            "tea-stall owner who warns the hero, a ferryman, a friend who comes with a torch, the doctor who "
            "helps...). Never the ghost, a villain or a victim; never someone who dies, is hurt, possessed or made "
            "fun of. The story stays the same story - they are small parts of it.\n")


def names_in_story(story):
    """The viewers' names that really made it into the story (only they are thanked)."""
    pairs = STATE.get("viewer_names") or []
    if not pairs:
        return []
    text = " ".join([str(story.get("title", ""))] + [str(c.get("name_local") or "") + " " + str(c.get("name") or "")
                                                     for c in story.get("characters") or [] if isinstance(c, dict)]
                    + [str(ln.get("text", "")) for sc in story.get("scenes") or [] if isinstance(sc, dict)
                       for ln in sc.get("lines") or [] if isinstance(ln, dict)])
    return [p for p in pairs if p[1] and p[1] in text]


def uniq_top_lines(lang, used_names):
    """Short lines right under the title of the description (Facebook keeps them - they come first)."""
    U = UNIQ.get(lang, UNIQ["bn"])
    rows = []
    dl = district_line(lang)
    if dl:
        rows.append(U["district_top"].format(line=dl))
    if used_names:
        rows.append(U["names_thanks"].format(names=", ".join(p[1] for p in used_names)))
    return "\n".join(rows)


def uniq_invites(lang, youtube=False):
    """The invitations at the end of the YouTube description and in the first comment."""
    U = UNIQ.get(lang, UNIQ["bn"])
    rows = []
    if env("DISTRICT_VOTE") != "0" and lang == "bn" and not NO_BAIT:
        rows.append(U["district_invite"].format(day=BN_DAYS[district_day()]))
    if youtube and env("VIEWER_NAMES") != "0" and not NO_BAIT:       # (only on YouTube: Facebook dislikes 'comment X' asks)
        rows.append(U["names_invite"])
    url = map_url()
    if url:
        rows.append(U["map_line"].format(url=url))
    return rows


def thank_named_viewers(used_names, results, lang):
    """A reply under each Facebook comment that asked for it: 'your name is in today's story' + the link."""
    if not used_names or not results.get("facebook") or DRY_RUN:
        return
    U = UNIQ.get(lang, UNIQ["bn"])
    for p in used_names:
        if len(p) >= 4 and p[3] == "fb" and p[2]:
            try:
                extras.fb_comment(p[2], f"{U['names_reply']} https://www.facebook.com/{results['facebook']}")
            except Exception as e:
                log("  thank-you reply not posted:", str(e)[:100])


# ----------------------------------------------------------------- 3) the ghost map (GitHub Pages)
MAP_DIR = os.path.join(HERE, "docs")
MAP_JSON = os.path.join(MAP_DIR, "stories.json")
MAP_HTML = os.path.join(MAP_DIR, "index.html")
MAP_VERSION = "ghost-map-v3"
MAP_PAGE = """<!doctype html>
<html lang="bn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<!-- ghost-map-v2 -->
<title>বাংলার ভূতের মানচিত্র</title>
<meta name="description" content="বাংলার প্রতিটা জেলার ভূতের গল্প - মানচিত্রে। Bengali horror stories on a map.">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>
:root{--bg:#0b0b10;--card:#16161f;--text:#f2efe9;--muted:#a9a3b5;--red:#e23b3b;--gold:#ffcf4a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font-family:"Noto Sans Bengali","Hind Siliguri",system-ui,sans-serif}
header{padding:18px 16px 8px;text-align:center}h1{margin:0;font-size:1.6rem;color:var(--gold)}
header p{margin:6px 0 0;color:var(--muted)}#map{height:60vh;margin:10px 12px;border-radius:14px;border:1px solid #2a2a38}
main{max-width:860px;margin:0 auto;padding:6px 16px 40px}.d{margin:18px 0 6px;font-size:1.15rem;color:var(--gold)}
.s{background:var(--card);border-radius:12px;padding:12px 14px;margin:8px 0;border-left:4px solid var(--red)}
.s b{display:block;margin-bottom:6px}.s a{color:#ffd9d9;margin-right:14px;text-decoration:none}
.s small{color:var(--muted)}.leaflet-popup-content a{margin-right:10px}
footer{color:var(--muted);text-align:center;font-size:.85rem;padding:20px}
</style></head><body>
<header><h1>👻 বাংলার ভূতের মানচিত্র</h1><p>লাল বিন্দু = আমাদের গল্প · সবুজ বিন্দু = শ্রোতাদের পাঠানো লোককথা</p>
<p id="folkc" style="color:#9be89b"></p>
<p><a href="cases.html" style="color:#ffcf4a;font-weight:700;text-decoration:none">📁 ভৈরব ঠাকুর, তারানাথ ও কর্ণপিশাচিনীর কেস ফাইল →</a></p></header>
<div id="map"></div><main id="list"><p>লোড হচ্ছে...</p></main>
<footer>প্রতিটা নতুন গল্পের সাথে মানচিত্র নিজে থেকেই বাড়ে · গল্পগুলো লোককথা অবলম্বনে / কাল্পনিক, যদি না অন্য কিছু লেখা থাকে</footer>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
var map=L.map('map',{scrollWheelZoom:false});map.fitBounds([[21.6,85.8],[27.3,89.9]]);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:12,attribution:'&copy; OpenStreetMap'}).addTo(map);
function esc(s){return String(s||'').replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function links(x){var o='';if(x.folk)return '<small>🗺️ '+esc(x.s||'')+'<br>— পাঠিয়েছেন '+esc(x.by||'একজন শ্রোতা')+'</small>';if(x.fb)o+='<a href="'+esc(x.fb)+'" target="_blank" rel="noopener">▶ Facebook</a>';
if(x.yt)o+='<a href="'+esc(x.yt)+'" target="_blank" rel="noopener">▶ YouTube</a>';return o}
fetch('stories.json?'+Date.now()).then(function(r){return r.json()}).then(function(all){
 all.sort(function(a,b){return (b.date||'').localeCompare(a.date||'')});var by={};
 all.forEach(function(x){if(x.lat&&x.lon){L.circleMarker([x.lat,x.lon],{radius:8,color:'#ffcf4a',weight:2,
  fillColor:x.folk?'#3fbf5f':'#e23b3b',fillOpacity:.9}).addTo(map).bindPopup('<b>'+esc(x.t)+'</b><br><small>'+esc(x.dn)+' · '
  +esc(x.date)+'</small><br>'+links(x))}(by[x.dn]=by[x.dn]||[]).push(x)});
 var h='';Object.keys(by).sort(function(a,b){return by[b].length-by[a].length}).forEach(function(d){
  h+='<div class="d">'+esc(d)+' ('+by[d].length+')</div>';by[d].forEach(function(x){
  h+='<div class="s"><b>'+esc(x.t)+'</b><small>'+esc(x.date)+'</small><br>'+links(x)+'</div>'})});
 document.getElementById('list').innerHTML=h||'<p>প্রথম গল্পের অপেক্ষা...</p>';
 var f=all.filter(function(x){return x.folk}),fc={};f.forEach(function(x){fc[x.dn]=(fc[x.dn]||0)+1});
 var top=Object.keys(fc).sort(function(a,b){return fc[b]-fc[a]}).slice(0,3).map(function(d){return esc(d)+' ('+fc[d]+')'});
 document.getElementById('folkc').innerHTML=f.length?('শ্রোতাদের পাঠানো লোককথা: '+f.length+'টি · সবচেয়ে বেশি: '+top.join(', ')):
  'আপনার এলাকার ভূতের লোককথা Telegram-এ আমাদের bot-কে "লোককথা" লিখে পাঠান - সেটা এখানে উঠবে';
}).catch(function(){document.getElementById('list').innerHTML='<p>এখনো কোনো গল্প যোগ হয়নি।</p>'});
</script></body></html>
"""
MAP_LIVE = {}


def map_url():
    """The map's address - only once GitHub Pages really shows it (no dead link is ever posted)."""
    if "url" in MAP_LIVE:
        return MAP_LIVE["url"]
    url = env("MAP_URL")
    if not url:                                      # (the main address keeps the privacy page; the map is /map/)
        repo = env("GITHUB_REPOSITORY")
        if "/" in repo:
            owner, name = repo.split("/", 1)
            url = f"https://{owner.lower()}.github.io/{name}/map/"
    ok = ""
    flag = os.path.join(MAP_DIR, "live.txt")
    if url and not MOCK and env("GHOST_MAP") != "0":
        for _try in range(3):                         # v87: one slow answer from GitHub Pages no longer turns off
            try:                                      # the story page and the podcast episode for the whole run
                r = requests.get(url, timeout=25)
                ok = url if r.ok and "ভূতের মানচিত্র" in r.content.decode("utf-8", "ignore") else ""
            except Exception:
                ok = ""
            if ok:
                break
            time.sleep(5)
        if not ok and os.path.exists(flag):           # it was live before: a short hiccup, keep using it
            ok = url
            log("  ghost map did not answer just now - it was live before, so its address is used")
    MAP_LIVE["url"] = ok
    if ok and not os.path.exists(flag) and not DRY_RUN:     # the first time it works: tell you on Telegram
        try:
            with open(flag, "w") as f:
                f.write(ok)
            push_now([flag], "ghost map is live")
            extras.telegram(f"🗺️ আপনার 'বাংলার ভূতের মানচিত্র' চালু হয়ে গেছে: {ok}\n"
                            "এখন থেকে প্রতিটা গল্পের প্রথম comment-এ এই link যাবে।")
        except Exception as e:
            log("  map notice skipped:", str(e)[:100])
    return ok


def _pin(title, key, lang, fb_id, yt_id, date, cat_name=""):
    d = DISTRICT[key]
    rnd = random.Random(str(fb_id or yt_id or title))     # the same story always gets the same spot
    return {"t": re.sub(r"\s*\|.*$", "", str(title)).strip()[:90], "d": key, "dn": f"{d[1]} ({d[2]})",
            "lat": round(d[3] + rnd.uniform(-0.12, 0.12), 4), "lon": round(d[4] + rnd.uniform(-0.12, 0.12), 4),
            "fb": f"https://www.facebook.com/watch/?v={fb_id}" if fb_id else "",
            "yt": f"https://youtu.be/{yt_id}" if yt_id else "", "cat": cat_name, "lang": lang, "date": date}


def ensure_map_page(history):
    """Makes the map website (docs/ folder) once - with the pins of the old stories whose place we can tell -
    so GitHub Pages can show it as soon as you switch Pages on."""
    if MOCK or DRY_RUN or env("GHOST_MAP") == "0" or env("GITHUB_ACTIONS") != "true":
        return
    try:
        cur = open(MAP_HTML, encoding="utf-8").read() if os.path.exists(MAP_HTML) else ""
    except Exception:
        cur = ""
    if MAP_VERSION in cur and os.path.exists(MAP_JSON):
        return
    os.makedirs(MAP_DIR, exist_ok=True)
    with open(MAP_HTML, "w", encoding="utf-8") as f:
        f.write(MAP_PAGE)
    with open(os.path.join(MAP_DIR, ".nojekyll"), "w") as f:
        f.write("")
    items = _jload(MAP_JSON, None)
    if not isinstance(items, list):
        items = []
        for h in history:
            if h.get("kind") or not (h.get("facebook") or h.get("youtube")):
                continue
            hits = district_hits(" ".join(str(h.get(k) or "") for k in ("title", "theme", "idea_used", "source")))
            key = h.get("district") or (max(hits, key=hits.get) if hits else None)
            if key in DISTRICT:
                items.append(_pin(h.get("title", ""), key, h.get("lang", "bn"), h.get("facebook"), h.get("youtube"),
                                  str(h.get("date", ""))[:10], h.get("category") or ""))
        _jsave(MAP_JSON, items)
    log(f"Ghost map website made (docs/ folder, {len(items)} old stories on it)")
    try:
        cases_page(history)
    except Exception as e:
        log("  case files skipped:", str(e)[:120])
    push_now([MAP_DIR], "ghost map website")


# ----------------------------------------------------------------- v70: the case files of our series (website)
CASES_HTML = os.path.join(MAP_DIR, "cases.html")
CASE_SERIES = [("bhairab", "🕵️ ভৈরব ঠাকুরের কেস ফাইল", "অলৌকিক রহস্যের সন্ধানী ভৈরব ঠাকুর আর তার সঙ্গী পল্টু"),
               ("taranath", "🕯️ তারানাথ তান্ত্রিকের খাতা", "বৃদ্ধ তারানাথ নিজের মুখে শোনান তাঁর জীবনের অভিজ্ঞতা"),
               ("karna", "👂 কর্ণপিশাচিনী", "নীলকণ্ঠ আচার্য, ভাগ্নে বাপি আর কানে-কানে কথা বলা সেই পিশাচিনী")]

# ===================================================================================================== v80: new series
# Five ORIGINAL horror series (13 Nov 2026), shaped after the KINDS of shows that are most heard in Bengali horror on
# YouTube and podcasts right now - late-night call-in shows, hospital / morgue night duty, railway nights, ghost-hunting
# teams, a lonely bungalow's register - with our own people, names and stories (nothing taken from any show).
# They take turns on Thursday and Saturday night; every episode is one complete case.
NEW_SERIES = {
    "nishi": {
        "bn": "নিশি-রেডিও", "hi": "निशि रेडियो", "icon": "📻",
        "about": "NISHI RADIO - a late-night Kolkata FM show at 1 AM where listeners phone in their own true ghost experience",
        "fmt": "RJ Mohona takes a listener's call live at night; the caller's experience is acted out in full, then back to the studio",
        "cast": [{"name": "Mohona", "name_local": "মোহনা", "gender": "female", "age": "adult", "kind": "human",
                  "look": "RJ Mohona, a Bengali woman of about thirty-five, shoulder-length wavy black hair, big silver "
                          "headphones round her neck, a dark kurta, a small red bindi, sitting at a radio desk with a "
                          "glowing ON AIR sign and a microphone, warm calm eyes"}],
        "voices": {"mohona": "Aoede"},
        "rule": ("Every episode is ONE complete call: RJ MOHONA opens the 1 AM show warmly, a listener (a NEW person "
                 "every time, with a name and a town) calls in and tells what happened to them - this is the main story, "
                 "acted out fully with its own people and scenes; Mohona comes back between the parts with one or two "
                 "short, gentle questions. The last scene is back in the studio, with ONE quiet chill that ties the call "
                 "to Mohona herself (never the same chill twice). The caller's story must have a clear start: who, where, "
                 "when, why they were there."),
        "bible": ("RJ MOHONA speaks softly and warmly, like a friend at night; never mocks a caller; says 'আপনি বলুন, "
                  "আমি শুনছি' kind of things; a little afraid herself but steady on air."),
        "themes": ["a call from a night-shift security guard of a closed cinema hall", "a call from a nurse in a rural "
                   "health centre", "a call from a truck driver on NH-19 at night", "a call from a girl alone in a PG in Salt Lake"],
        "q": {"bn": ["ভূতের অভিজ্ঞতা রেডিও", "সত্যি ভৌতিক অভিজ্ঞতা শ্রোতার", "bhoot fm style golpo"], "hi": ["real horror call radio", "listener horror experience hindi"]},
    },
    "morg": {
        "bn": "মর্গের খাতা", "hi": "मुर्दाघर की डायरी", "icon": "🏥",
        "about": "THE MORGUE REGISTER - night duty in the morgue of an old Kolkata hospital, one body and one night each time",
        "fmt": "old night-guard Haradhan tells young doctor Ritam about one body and one night from his register",
        "cast": [{"name": "Haradhan", "name_local": "হারাধন", "gender": "male", "age": "old", "kind": "human",
                  "look": "Haradhan, the morgue's night guard, a lean Bengali man of about sixty-two, grey stubble, deep "
                          "lines on his face, a faded khaki uniform shirt, a bunch of old keys at his waist, an old torch "
                          "and a thick register book"},
                 {"name": "Ritam", "name_local": "ঋতম", "gender": "male", "age": "young", "kind": "human",
                  "look": "Dr Ritam, a young Bengali intern of about twenty-six, neat short hair, thin glasses, a white "
                          "doctor's coat over a blue shirt, a stethoscope round his neck, tired curious eyes"}],
        "voices": {"haradhan": "Schedar", "ritam": "Umbriel"},
        "rule": ("Every episode is ONE complete case from HARADHAN's old morgue register (a different body, a different "
                 "year): young DR RITAM, new on night duty, asks; Haradhan tells - and the night of that case is acted "
                 "out in full. Real hospital detail (cold room, tags, the lift, the long corridor, the night staff), "
                 "respectful to the dead, no gore. End: back in the present night, one small sign that the case is not "
                 "over."),
        "bible": ("HARADHAN speaks slowly, plainly, like an old worker who has seen everything; calls Ritam 'ডাক্তারবাবু'; "
                  "never boasts, respects the dead. RITAM is rational, polite, slowly shaken."),
        "themes": ["the body that came back to bed number nine", "a tag with a name that was never written",
                   "the night the cold-room door would not stay shut"],
        "q": {"bn": ["হাসপাতালের ভূতের গল্প", "মর্গের ভূতের গল্প", "hospital horror story bangla"], "hi": ["hospital horror story hindi", "मुर्दाघर की कहानी"]},
    },
    "local": {
        "bn": "শেষ লোকাল", "hi": "आख़िरी लोकल", "icon": "🚆",
        "about": "THE LAST LOCAL - the last local train of the night on a Kolkata suburban line, one passenger each time",
        "fmt": "old guard Anadi Bose remembers one passenger from one last-local night",
        "cast": [{"name": "Anadi", "name_local": "অনাদি", "gender": "male", "age": "old", "kind": "human",
                  "look": "Guard Anadi Bose, a Bengali railway guard of about fifty-six, grey moustache, a black railway "
                          "coat with brass buttons, a guard's cap, a green-and-red signal lamp in his hand, kind tired eyes"}],
        "voices": {"anadi": "Alnilam"},
        "rule": ("Every episode is ONE passenger on the last local of the night (a different line and station each time - "
                 "Sealdah south, Howrah main, Bandel, Canning ...): GUARD ANADI BOSE remembers; the passenger's night is "
                 "acted out in full - the empty compartment, the dark platforms, the station that should not be there. "
                 "Clear start: who boarded, where, why so late. End: Anadi's last line about that train."),
        "bible": ("ANADI speaks like a gentle old railwayman: short sentences, railway words (প্ল্যাটফর্ম, সিগন্যাল, "
                  "গার্ডের কামরা), a little sad, never laughs at the dead."),
        "themes": ["the woman who got down at a station that closed in 1971", "the compartment where the fan turned by itself",
                   "the child who asked for the last stop every night"],
        "q": {"bn": ["ট্রেনের ভূতের গল্প", "লোকাল ট্রেনের ভূত", "railway station bhuter golpo"], "hi": ["train horror story hindi", "रेलवे स्टेशन भूत"]},
    },
    "tadanta": {
        "bn": "রাত-তদন্ত", "hi": "रात की तहक़ीक़ात", "icon": "🔦",
        "about": "NIGHT INVESTIGATION - a young ghost-hunting team with a camera and a sound recorder spends one night in a haunted place",
        "fmt": "Riya and Tanmoy's team spends one night in a haunted place with their camera and recorder",
        "cast": [{"name": "Riya", "name_local": "রিয়া", "gender": "female", "age": "young", "kind": "human",
                  "look": "Riya Sen, the team leader, a Bengali woman of about twenty-six, hair in a high ponytail, a dark "
                          "green jacket, cargo trousers, a small digital sound recorder in her hand, a headlamp, brave sharp eyes"},
                 {"name": "Tanmoy", "name_local": "তন্ময়", "gender": "male", "age": "young", "kind": "human",
                  "look": "Tanmoy, the cameraman, a stocky Bengali man of about twenty-eight, short beard, a black hoodie, "
                          "a camera with a night-vision light on his shoulder, a backpack of cables"}],
        "voices": {"riya": "Zephyr", "tanmoy": "Orus"},
        "rule": ("Every episode is ONE night in ONE real-sounding haunted place of Bengal (a different place every time): "
                 "RIYA (believes, careful) and TANMOY (does not believe, jokes) arrive at dusk, set up the camera and "
                 "recorder, talk to one local person, and the night goes wrong step by step; the recorder catches a "
                 "voice. Clear start (why this place, who told them about it). End: the next morning, what the "
                 "recording really says."),
        "bible": ("RIYA is calm, brave, respectful to the place, speaks quickly when excited. TANMOY makes jokes to hide "
                  "fear, calls her 'রিয়াদি', is the first to run and the first to come back for her."),
        "themes": ["a closed jute mill by the Hooghly", "an abandoned TB sanatorium in the hills", "a rajbari with one locked room"],
        "q": {"bn": ["প্যারানর্মাল ইনভেস্টিগেশন বাংলা", "ভূতুড়ে জায়গায় এক রাত", "ghost hunting bangla"], "hi": ["paranormal investigation hindi", "haunted place one night hindi"]},
    },
    "bungalow": {
        "bn": "ডাকবাংলোর খাতা", "hi": "डाक बंगले का रजिस्टर", "icon": "🏚️",
        "about": "THE BUNGALOW REGISTER - an old forest dak bungalow in Purulia; one guest's night from its visitors' book each time",
        "fmt": "old chowkidar Mahadeb reads one old entry from the visitors' book and that guest's night is told",
        "cast": [{"name": "Mahadeb", "name_local": "মহাদেব", "gender": "male", "age": "old", "kind": "human",
                  "look": "Mahadeb Mahato, the chowkidar of an old forest dak bungalow, a dark thin Bengali man of about "
                          "sixty-five, white stubble, a checked gamchha on his shoulder, a brown shawl, a hurricane lantern, "
                          "an old cloth-bound visitors' book under his arm"}],
        "voices": {"mahadeb": "Iapetus"},
        "rule": ("Every episode is ONE entry of the bungalow's old visitors' book (a different year and guest each time): "
                 "CHOWKIDAR MAHADEB opens the book by lantern light and the guest's night is acted out in full - the "
                 "forest, the generator going off, the room at the end of the verandah. Clear start (who came, from where, "
                 "why). End: Mahadeb closes the book - and the last line in it is new."),
        "bible": ("MAHADEB speaks in plain Purulia-touched Bengali, slowly, kind but full of warnings he never fully explains; "
                  "calls guests 'বাবু' / 'দিদিমণি'."),
        "themes": ["a young couple on their honeymoon in 1984", "a forest officer in the monsoon of 1962", "three college friends in the winter of 1998"],
        "q": {"bn": ["ডাকবাংলোর ভূতের গল্প", "জঙ্গলের বাংলোর ভূত", "purulia bhuter golpo"], "hi": ["dak bungalow horror story", "jungle bungalow bhoot"]},
    },
}
SERIES_IDS = ("bhairab", "taranath", "karna") + tuple(NEW_SERIES)
for _k, _s in NEW_SERIES.items():
    LANGS["bn"][_k] = f"{_s['bn']} #{{n}}"
    LANGS["bn"][_k + "_pl"] = f"{_s['bn']} - {_k.title()} Horror Series"
    LANGS["hi"][_k] = f"{_s['hi']} #{{n}}"
    LANGS["hi"][_k + "_pl"] = f"{_s['hi']} - {_k.title()} Horror Series"
    SERIES_RX[_k] = re.escape(_s["bn"]) + "|" + re.escape(_s["hi"])
    SERIES_BIBLE[_k] = _s["bible"]
    SERIES_VOICES.update(_s["voices"])
    CASE_SERIES.append((_k, f"{_s['icon']} {_s['bn']}", _s["about"].split(" - ", 1)[-1]))
    extras.CAT_QUERIES[("horror", _k)] = _s["q"]       # (its own YouTube search for this week's trend)


def series_cast(special, theme="", crossover=False):
    """the fixed people of a series (old and new)"""
    if special in NEW_SERIES:
        return [dict(c) for c in NEW_SERIES[special]["cast"]]
    return {"bhairab": BHAIRAB + (KARNA if crossover else []),
            "taranath": TARANATH + (MADHU_CAST if theme == "madhusundari" else []), "karna": KARNA}.get(special, [])


def series_label(special, L):
    if special in NEW_SERIES or special in ("taranath", "karna"):
        return L[special].split(" #")[0]
    if special == "bhairab":
        return L["bhairab"].split(" #")[0].replace("ের কেস", "").replace(" का केस", "")
    return None


def pick_new_series(history):
    """the next of our new series: the one not heard for the longest time (a series that people clearly watch
    less is given fewer turns once there are numbers)"""
    last = {k: "" for k in NEW_SERIES}
    sc = {k: [] for k in NEW_SERIES}
    for h in history:
        if h.get("special") in NEW_SERIES:
            last[h["special"]] = max(last[h["special"]], str(h.get("date", "")))
            if h.get("stats"):
                sc[h["special"]].append(extras.score(h["stats"]))
    avg = {k: (sum(v) / len(v)) for k, v in sc.items() if len(v) >= 3}
    weak = {k for k, a in avg.items() if avg and a < 0.5 * (sum(avg.values()) / len(avg))}
    order = sorted(NEW_SERIES, key=lambda k: (k in weak, last[k]))
    return order[0]


def new_series_rule(special, history, lang):
    s = NEW_SERIES[special]
    n = 1 + sum(1 for h in history if h.get("special") == special)
    return (f"\nOUR OWN ORIGINAL SERIES '{s['bn']}' ({s['about']}), episode {n} - never copy any existing show, "
            f"podcast, book or film; our own people and stories only.\n{s['rule']}\nThe fixed people and their looks "
            f"(use EXACTLY these names and looks): {json.dumps(s['cast'], ensure_ascii=False)}. Every other person is "
            "new in this episode. Women are always played as women.\n")


def cases_page(history):
    """docs/cases.html: every case of our three series in order - where it happened, whether it is solved, what
    happened (once it is over) and the links to every part. New viewers can watch a series from its first case.
    Returns True when the page changed."""
    import html
    if MOCK or DRY_RUN or env("GHOST_MAP") == "0" or env("CASE_FILES") == "0":
        return False
    bible = _jload(BIBLE_FILE, {})
    e = lambda s: html.escape(str(s or ""))
    body, total = "", 0
    for sp, head, about in CASE_SERIES:
        cases = {}
        for h in history:
            if h.get("special") != sp or h.get("kind") or not (h.get("facebook") or h.get("youtube")):
                continue
            base = re.sub(r"\s*\|.*$", "", str(h.get("title") or "")).strip()
            if base:
                cases.setdefault(h.get("series_id") or base, {"t": base, "parts": []})["parts"].append(h)
        if not cases:
            continue
        body += f'<h2>{e(head)}</h2><p class="a">{e(about)}</p>'
        for c in sorted(cases.values(), key=lambda c: str(c["parts"][0].get("date") or ""), reverse=True):
            parts = sorted(c["parts"], key=lambda h: (int(h.get("part") or 0), str(h.get("date") or "")))
            last = parts[-1]
            open_ = bool(last.get("continues"))
            dk = next((h.get("district") for h in parts if h.get("district") in DISTRICT), None)
            summ = next((b.get("summary") for b in bible.get(sp) or [] if b.get("title") == c["t"]), "")
            tag = next((h.get("tagline") for h in parts if h.get("tagline")), "")
            links = ""
            for h in parts:
                lab = f"পর্ব {str(h.get('part')).translate(str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯'))}" if h.get("part") else "গল্প"
                links += f'<span class="p">{lab}: '
                if h.get("facebook"):
                    links += f'<a href="https://www.facebook.com/watch/?v={e(h["facebook"])}" target="_blank" rel="noopener">▶ Facebook</a>'
                if h.get("youtube"):
                    links += f'<a href="https://youtu.be/{e(h["youtube"])}" target="_blank" rel="noopener">▶ YouTube</a>'
                links += "</span>"
            body += (f'<div class="c{" o" if open_ else ""}"><b>{e(c["t"])}</b>'
                     f'<small>{e(str(parts[0].get("date") or "")[:10])}'
                     + (f' · {e(DISTRICT[dk][1])}' if dk else "")
                     + (" · ⏳ চলছে - পরের পর্ব আসছে" if open_ else " · ✅ শেষ হয়েছে") + "</small>"
                     + (f"<p>{e(tag)}</p>" if tag else "")
                     + (f"<p>{e(summ)}</p>" if summ and not open_ and re.search(r"[\u0980-\u09FF]", str(summ)) else "")
                     + links + "</div>")
            total += 1
    if not total:
        return False
    page = ("""<!doctype html>
<html lang="bn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>কেস ফাইল - ভূতের গল্পের সিরিজ</title>
<meta name="description" content="ভৈরব ঠাকুর, তারানাথ তান্ত্রিক আর কর্ণপিশাচিনীর সব গল্প - প্রথম থেকে পরপর।">
<style>
:root{--bg:#0b0b10;--card:#16161f;--text:#f2efe9;--muted:#a9a3b5;--red:#e23b3b;--gold:#ffcf4a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font-family:"Noto Sans Bengali","Hind Siliguri",system-ui,sans-serif}
header{padding:18px 16px 4px;text-align:center}h1{margin:0;font-size:1.5rem;color:var(--gold)}
header a{color:var(--gold);text-decoration:none;font-weight:700}main{max-width:860px;margin:0 auto;padding:6px 16px 40px}
h2{margin:26px 0 2px;font-size:1.25rem;color:var(--gold)}.a{margin:0 0 8px;color:var(--muted)}
.c{background:var(--card);border-radius:12px;padding:12px 14px;margin:10px 0;border-left:4px solid #3c8f5a}
.c.o{border-left-color:var(--red)}.c b{display:block;font-size:1.05rem}.c small{color:var(--muted)}
.c p{margin:8px 0;line-height:1.55}.p{display:inline-block;margin:8px 14px 0 0}.p a{color:#ffd9d9;margin-left:8px;text-decoration:none}
footer{color:var(--muted);text-align:center;font-size:.85rem;padding:20px}
</style></head><body>
<header><h1>📁 কেস ফাইল</h1><p><a href="./">← ভূতের মানচিত্রে ফিরুন</a></p></header><main>"""
            + body + "</main><footer>নতুন পর্ব এলেই এই পাতা নিজে থেকে বদলায় · গল্পগুলো কাল্পনিক</footer></body></html>\n")
    try:
        if os.path.exists(CASES_HTML) and open(CASES_HTML, encoding="utf-8").read() == page:
            return False
    except Exception:
        pass
    os.makedirs(MAP_DIR, exist_ok=True)
    with open(CASES_HTML, "w", encoding="utf-8") as f:
        f.write(page)
    log(f"  case files website: {total} cases")
    return True


def map_add(story, title, results, lang, cat_name=""):
    """The new story's pin on the ghost map (docs/stories.json), saved to GitHub at once. Returns its district."""
    if env("GHOST_MAP") == "0" or not (results.get("facebook") or results.get("youtube")):
        return None
    key = STATE.get("district") or story_district(story)
    if not key or key not in DISTRICT:
        log("  ghost map: this story is not set in a district of West Bengal - no pin")
        return None
    if MOCK or DRY_RUN:
        return key
    os.makedirs(MAP_DIR, exist_ok=True)
    items = _jload(MAP_JSON, [])
    items = items if isinstance(items, list) else []
    pin = _pin(title, key, lang, results.get("facebook"), results.get("youtube"),
               dt.datetime.now(extras.IST).date().isoformat(), cat_name)
    if not any((pin["fb"] and x.get("fb") == pin["fb"]) or (pin["yt"] and x.get("yt") == pin["yt"]) for x in items):
        items.append(pin)
        _jsave(MAP_JSON, items[-3000:])
    if not os.path.exists(MAP_HTML):
        with open(MAP_HTML, "w", encoding="utf-8") as f:
            f.write(MAP_PAGE)
    log(f"  ghost map: pin in {DISTRICT[key][2]} ({len(items)} stories on the map)")
    push_now([MAP_DIR], "ghost map: new story")
    return key


# ----------------------------------------------------------------- 1) the ghost dictionary (weekly)
GHOST_FILE = os.path.join(HERE, "assets", "ghost_dict.json")      # which ghosts were already told
GHOST_DICT = [   # Bengali folk belief (public domain), in the order they are told: bn, hi, English, gender, look
    ("শাঁকচুন্নি", "शाँकचुन्नी", "Shakchunni", "female",
     "the ghost of a married woman in a white sari with red-bordered conch-shell bangles, sitting in a tree beside a "
     "village pond at night"),
    ("ব্রহ্মদৈত্য", "ब्रह्मदैत्य", "Brahmadaitya", "male",
     "the tall pale ghost of an old Brahmin with a sacred thread and a white dhoti, sitting in an ancient bel tree"),
    ("নিশি", "निशि", "Nishi", "female",
     "a dark night spirit standing outside a village hut's door at midnight, calling a sleeping person's name"),
    ("মেছোভূত", "मेछो भूत", "Mechho Bhoot", "male",
     "a thin hungry ghost by a village pond at night, reaching for a basket of fresh fish"),
    ("পেত্নী", "पेत्नी", "Petni", "female",
     "a female ghost with long loose black hair and backward-turned feet, standing under a tamarind tree"),
    ("স্কন্ধকাটা", "स्कंधकाटा", "Skondhokata", "male",
     "a headless figure walking along a railway line between foggy paddy fields at night"),
    ("গেছোভূত", "गेछो भूत", "Gechho Bhoot", "male",
     "a ghost crouching high in the branches of a giant banyan tree above a dark village path"),
    ("আলেয়া", "आलेया", "Aleya", "male",
     "eerie floating ghost lights glowing over a dark marsh at night, luring a lone traveller"),
    ("কানাভুলো", "कानाभुलो", "Kanabhulo", "male",
     "a lone villager with a lantern lost in endless foggy fields at night, a shadowy spirit leading him in circles"),
    ("বেঘোভূত", "बेघो भूत", "Begho Bhoot", "male",
     "the restless spirit of a man taken by a tiger, in the dark mangrove forest of the Sundarbans"),
    ("চোরাচুন্নি", "चोराचुन्नी", "Chorachunni", "female",
     "a shadowy female ghost slipping into a village house through a window on a moonless night"),
    ("পেঁচাপেঁচি", "पेंचापेंची", "Penchapechi", "male",
     "an owl-like ghost with glowing eyes following a traveller through a dark forest"),
    ("যক্ষ", "यक्ष", "Jokkho", "male",
     "a guardian spirit of hidden treasure in the dark cellar of an old abandoned zamindar house"),
    ("একানড়ে", "एकानड़े", "Ekanore", "male",
     "a very tall thin one-legged spirit standing among palm trees at dusk"),
    ("পিশাচ", "पिशाच", "Pishach", "male",
     "a gaunt pishach spirit at a riverside cremation ground at midnight, eyes glowing"),
    ("চুড়েল", "चुड़ैल", "Churel", "female",
     "a churel spirit of north Indian folklore, a woman in white on a lonely village road at night"),
    ("বেতাল", "बेताल", "Vetal", "male",
     "a vetal spirit hanging upside down from a tree at a cremation ground, as in the old Vetal tales"),
    ("ব্রহ্মরাক্ষস", "ब्रह्मराक्षस", "Brahmarakshas", "male",
     "a fierce scholar-demon with a sacred thread in an old ruined temple at night"),
]


def ghost_dict_due():
    """Today's ghost for the dictionary, or None (only on its day, once a week). Returns (entry, number)."""
    if env("GHOST_DICT") == "0":
        return None
    try:
        day = int(env("GHOST_DICT_DAY") or 3)                    # 3 = Thursday
    except ValueError:
        day = 3
    if dt.datetime.now(extras.IST).weekday() != day:
        return None
    done = (_jload(GHOST_FILE, {}) or {}).get("done") or []
    if done and _age_days(done[-1]) < 6:
        return None
    told = {str(d.get("ghost")) for d in done}
    entry = next((g for g in GHOST_DICT if g[2] not in told), None)
    if not entry:
        log("Ghost dictionary: every ghost on our list has been told")
        return None
    return entry, len(done) + 1


def make_ghost_dictionary(due):
    """A ~40-second film about ONE ghost of Bengali folk belief - who it is, where it is said to live, its signs
    and its rule - told as folk belief. Facebook Reel + YouTube Short at 11 AM. Returns True if YouTube got it."""
    global WORK, FONT
    (bn, hi, en, gender, look), n = due
    chan = (env("CHANNEL_LANG") or "bn").lower()
    lang = chan if chan in LANGS else "bn"
    name = bn if lang == "bn" else hi
    U = UNIQ[lang]
    key = env("GEMINI_API_KEY")
    script = None
    if MOCK:
        script = {"lines": [{"speaker": "narrator", "emotion": "eerie", "text": f"লোকবিশ্বাস বলে, {name} থাকে পুকুরপাড়ের গাছে।"},
                            {"speaker": "narrator", "emotion": "whisper", "text": "অমাবস্যার রাতে সে নেমে আসে।"},
                            {"speaker": "narrator", "emotion": "tense", "text": "তার পায়ের পাতা থাকে উল্টো দিকে।"},
                            {"speaker": "narrator", "emotion": "whisper", "text": "আপনার গ্রামে কি কেউ তাকে দেখেছে?"}],
                  "pic1": look, "pic2": f"close view of {look}", "summary": f"{name} - বাংলার লোকবিশ্বাসের ভূত।"}
    else:
        ask = (f"Write a short {'Bengali (Kolkata cholit bhasha)' if lang == 'bn' else 'Hindi'} narration about "
               f"'{name}' ({en}) of Bengali / Indian FOLK BELIEF: {look}. 4 or 5 short lines, 50-65 words in all: "
               "who or what it is, where folk belief says it is found, its signs, its rule, and how people "
               f"traditionally keep safe. Tell it as folk belief ('{'লোকবিশ্বাস বলে' if lang == 'bn' else 'लोग कहते हैं'}"
               "...'), never as a proven fact; eerie but never gory; no clock times. The last line is a chilling "
               "question to the listener. Answer ONLY JSON: {\"lines\": [{\"speaker\": \"narrator\", \"emotion\": "
               "\"eerie|whisper|tense\", \"text\": \"\"}], \"pic1\": \"English picture prompt: the spirit in its place "
               "at night, cinematic\", \"pic2\": \"English picture prompt: a closer, frightening view of it\", "
               "\"summary\": \"1-2 sentences in the same language\"}")
        for model in extras.text_models(key)[:3] if key else []:
            try:
                r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                                  json={"contents": [{"parts": [{"text": ask}]}],
                                        "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"}},
                                  timeout=120)
                if r.ok:
                    js = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                    if isinstance(js, dict) and isinstance(js.get("lines"), list) and len(js["lines"]) >= 3:
                        script = js
                        break
            except Exception:
                continue
    if not script:
        raise RuntimeError("the narration could not be written")
    lines = [{"speaker": "narrator", "emotion": str(ln.get("emotion") or "eerie"), "text": str(ln.get("text")).strip()}
             for ln in script["lines"][:6] if isinstance(ln, dict) and str(ln.get("text", "")).strip()]
    base_work = WORK
    WORK = os.path.join(base_work, "ghost_dict")
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    try:
        FONT = find_font(lang)
        story = {"title": name, "setting": "a Bengal village at night",
                 "characters": [{"name": en, "gender": gender, "age": "adult", "kind": "ghost", "look": look}]}
        cast = Cast(story)
        voices = Voices(lang, cast)
        seed = random.randint(1, 1_000_000)
        pics = []
        for k, prm in enumerate((script.get("pic1") or look, script.get("pic2") or f"close view of {look}")):
            p = os.path.join(WORK, f"gd_{k}.jpg")
            if make_image(cast, str(prm)[:600], "a Bengal village at night", [en], p, seed + k):
                pics.append(p)
        if not pics:
            raise RuntimeError("no pictures")
        half = max(1, (len(lines) + 1) // 2)
        parts = [{"image": pics[0], "lines": lines[:half], "sounds": ["wind"], "mood": "creepy", "voices": voices},
                 {"image": pics[-1], "lines": lines[half:] or lines[-1:], "sounds": [], "mood": "scary",
                  "voices": voices}]
        STING_AT[0], STORY_PART[0], HOOK_TEXT[0] = 0, 0, ""
        nn = str(n).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else str(n)
        # the 9:16 film (big picture, the words on top, big subtitles below) IS the Short
        STATE["top_text"] = (U["dict_band"].format(n=nn), U["dict_hook"].format(name=name))
        GEMINI_CACHE.clear()
        wide = os.path.join(WORK, "gd_wide.mp4")
        PORTRAIT[0] = None
        VOICE_CONTEXT[0] = "teaser"                      # the 2 PM story keeps its share of Gemini's voice
        try:
            build_video(parts, lang, wide)
        finally:
            VOICE_CONTEXT[0] = "main"
        short = os.path.join(WORK, "gd_short.mp4")
        if PORTRAIT[0] and os.path.exists(PORTRAIT[0]):
            run(["ffmpeg", "-y", "-i", PORTRAIT[0], "-t", "88", "-c", "copy", "-movflags", "+faststart", short])
        else:
            extras.make_teaser(wide, 0.0, min(88.0, duration(wide)), short, FONT, U["dict_hook"].format(name=name),
                               U["dict_band"].format(n=nn), WORK, tagline=U["dict_tagline"],
                               colors=((255, 230, 0), (200, 0, 20)))
        PORTRAIT[0] = None
        title = U["dict_title"].format(n=nn, name=name)
        page = env(f"PAGE_NAME_{lang.upper()}") or env("PAGE_NAME") or LANGS[lang]["page_default"]
        desc = (U["dict_desc"].format(name=name, summary=str(script.get("summary") or "").strip()) + "\n\n"
                + f"{page} · {LANGS[lang]['ai_note']}")
        tags = (["#ভূতেরঅভিধান", "#" + name.replace(" ", ""), "#বাংলারভূত", "#ভূতেরগল্প", "#BengaliFolklore"]
                if lang == "bn" else ["#भूतोंकाशब्दकोश", "#" + name.replace(" ", ""), "#भूत", "#Folklore", "#Shorts"])
        log(f"Ghost dictionary film ready: {title} ({duration(short):.0f} s)")
        if DRY_RUN or MOCK:
            return False
        at = dt.datetime.now(extras.IST).replace(hour=int(env("GHOST_DICT_HOUR") or 11), minute=0, second=0,
                                                  microsecond=0)
        at = max(at, dt.datetime.now(extras.IST) + dt.timedelta(minutes=15))
        rec = {"date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "ghost": en, "n": n,
               "title": title, "lang": lang}
        if env("FB_REELS") != "0":
            try:
                rec["fb_reel"] = extras.fb_post_reel(short, f"{title}\n\n{desc}\n\n{' '.join(tags)}", at=at)
                log("Ghost dictionary Facebook Reel:", rec["fb_reel"])
            except Exception as e:
                log("  ghost dictionary Reel skipped:", str(e)[:200])
        if extras.yt_extra_ok() and env("YT_SHORTS") != "0":
            try:
                extras.PUBLISH["at"], extras.PUBLISH["used"] = at, False
                yd = extras.search_head("horror", lang, "", [f"{name} কে" if lang == "bn" else f"{name} कौन",
                                                             f"{en} ghost", "Bengali ghost"]) + "\n\n" + desc
                loc = extras.shorts_localizations(extras.yt_localizations(title, yd, lang, key), yd)
                rec["yt_short"] = post_to_youtube(short, None, f"{title} #Shorts"[:100], yd, tags, lang, loc)
                log("Ghost dictionary YouTube Short:", rec["yt_short"])
                try:
                    extras.yt_add_to_playlist(rec["yt_short"], U["dict_playlist"], lang)
                except Exception as e:
                    log("  ghost dictionary playlist skipped:", str(e)[:120])
            except Exception as e:
                log("  ghost dictionary Short skipped:", str(e)[:200])
        if rec.get("fb_reel") or rec.get("yt_short"):
            gd = _jload(GHOST_FILE, {}) or {}
            gd["done"] = (gd.get("done") or []) + [rec]
            _jsave(GHOST_FILE, gd)
            push_now([GHOST_FILE], "ghost dictionary posted")
            extras.telegram(f"👻 {title} - বেলা {at.strftime('%I:%M').lstrip('0')}-এ Facebook Reel"
                            + (" আর YouTube Short" if rec.get("yt_short") else "") + " হিসেবে আসবে।")
        return bool(rec.get("yt_short"))
    finally:
        WORK = base_work
        STING_AT[0], HOOK_TEXT[0] = 0, ""
        PORTRAIT[0] = None


# ----------------------------------------------------------------- 4) the monthly night-long marathon
def marathon_items(history, lang, max_n=12):
    """The month's most-watched stories (one language) for the night-long video, best first."""
    pool = []
    for h in history[-160:]:
        whole = (not h.get("kind") and not h.get("part")) or h.get("kind") == "series_full"   # never half a series
        if _age_days(h) <= 31 and h.get("facebook") and h.get("lang") == lang and whole:
            st = h.get("stats") or {}
            pool.append((extras.score(st) if st else 0, h))
    pool.sort(key=lambda x: -x[0])
    return [h for _s, h in pool[:max_n]]


def _probe_wh(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
               "-of", "csv=p=0:s=x", path]).strip().splitlines()[0]
    w, h = out.split("x")[:2]
    return int(w), int(h)


def _fill_clip(src, dst, W, H):
    """Any video into W x H: the whole picture in the middle, a dark blurred copy of it filling the rest
    (no black bars). Same codec settings for every piece, so the pieces join without a new encode."""
    fc = (f"[0:v]split[a][b];[a]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,"
          f"crop={W // 4}:{H // 4},boxblur=6:1,scale={W}:{H},eq=brightness=-0.25[bg];"
          f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,fps=25,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-i", src, "-filter_complex", fc, "-map", "[v]", "-map", "0:a:0",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-maxrate", "3000k", "-bufsize", "6000k",
         "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", dst])
    return dst


def _hours_text(sec, lang):
    U = UNIQ.get(lang, UNIQ["bn"])
    m = int(round(sec / 60.0))
    h, mm = divmod(m, 60)
    if mm >= 50:
        h, mm = h + 1, 0
    elif mm < 10:
        mm = 0
    else:
        mm = int(round(mm / 5.0)) * 5
    txt = U["hours_min"].format(h=h, m=mm) if mm else U["hours"].format(h=h)
    return txt.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else txt


def make_marathon(history):
    """FIRST SUNDAY OF THE MONTH (instead of the weekly compilation): 'রাতভর ভূতের গল্প' - the month's best
    stories in one 2-3 hour video, to listen to at night. Facebook gets it in 9:16 like our stories, YouTube in
    16:9. Returns True when it is done (or was already done this month)."""
    global FONT
    month = dt.datetime.now(extras.IST).strftime("%Y-%m")
    if any(h.get("marathon") and h.get("month") == month for h in history):
        log("Night marathon: already out this month")
        return True
    langs = [h.get("lang") for h in history[-160:] if h.get("facebook") and not h.get("kind")]
    lang = env("LANGUAGE") if env("LANGUAGE") in LANGS else (max(set(langs), key=langs.count) if langs else "bn")
    items = marathon_items(history, lang, max_n=int(env("MARATHON_MAX") or 12))
    if len(items) < 4:
        log(f"Night marathon: only {len(items)} stories this month - the weekly compilation instead")
        return False
    L, U = LANGS[lang], UNIQ[lang]
    FONT = find_font(lang)
    limit = float(env("MARATHON_MIN") or 180) * 60
    raws, t = [], 0.0
    for k, h in enumerate(items):
        if t >= limit - 600:                          # (within 10 minutes of the limit: long enough)
            break
        try:
            src, length = extras.fb_video_source(h["facebook"])
            if not src:
                raise RuntimeError("no video link")
            if length and t + length > limit + 300 and len(raws) >= 4:
                continue                              # too long for what is left - perhaps a shorter one fits
            raw = extras.download(src, os.path.join(WORK, f"mraw_{k:02d}.mp4"))
            d = duration(raw)
            raws.append((raw, d, h, _probe_wh(raw)))
            t += d
            log(f"  marathon: {str(h.get('title', ''))[:50]} ({d / 60:.0f} min)")
        except Exception as e:
            log(f"  marathon: one story left out ({str(e)[:150]})")
    if len(raws) < 4:
        log("Night marathon: not enough videos could be downloaded - the weekly compilation instead")
        for r in raws:
            if os.path.exists(r[0]):
                os.remove(r[0])
        return False
    portrait = sum(1 for r in raws if r[3][1] > r[3][0]) * 2 > len(raws)
    W, H = (720, 1280) if portrait else (1280, 720)
    clips, chapters, frames, t = [], [], [], 0.0
    for k, (raw, d, h, _wh) in enumerate(raws):
        try:
            c = _fill_clip(raw, os.path.join(WORK, f"m_{k:02d}.mp4"), W, H)
            fr = os.path.join(WORK, f"mfr_{k}.jpg")
            run(["ffmpeg", "-y", "-ss", f"{min(40, d / 3):.1f}", "-i", c, "-frames:v", "1", fr])
            chapters.append((t, re.sub(r"\s*\|.*$", "", str(h.get("title") or f"{k + 1}")).strip()))
            frames.append(fr)
            clips.append(c)
            t += duration(c)
        except Exception as e:
            log(f"  marathon: one story left out ({str(e)[:150]})")
        finally:
            if os.path.exists(raw):
                os.remove(raw)
    if len(clips) < 4:
        log("Night marathon: not enough videos - the weekly compilation instead")
        return False
    lst = os.path.join(WORK, "marathon.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(c)}'\n" for c in clips)
    video = os.path.join(WORK, "marathon.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", video])
    for c in clips:
        os.remove(c)
    nn = str(len(clips))
    title = U["marathon_title"].format(n=nn.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn"
                                       else nn, h=_hours_text(t, lang))[:99]
    base = extras.collage(frames, os.path.join(WORK, "m_thumb_base.jpg"))
    thumb = os.path.join(WORK, "m_thumbnail.jpg")
    make_thumbnail(base, U["marathon_thumb"], thumb, _hours_text(t, lang))
    chap = L["chapters"] + "\n" + "\n".join(f"{extras.fmt_time(s)} {n[:60]}" for s, n in chapters)
    tags = (["#ভূতেরগল্প", "#রাতভরভূতেরগল্প", "#BengaliHorrorStory", "#BhuterGolpo", "#HorrorMarathon"]
            if lang == "bn" else ["#BhootKiKahani", "#HorrorStories", "#HindiHorrorStories", "#HorrorMarathon"])
    description = f"{title}\n\n{U['marathon_intro']}\n\n{chap}\n\n{L['ai_note']}\n\n{' '.join(tags)}"
    log(f"Night marathon ready: {t / 60:.0f} minutes, {len(clips)} stories ({'9:16' if portrait else '16:9'})")
    if DRY_RUN:
        return True
    results = {}
    PORTRAIT[0] = video if portrait else None          # Facebook: the way our stories look there
    try:
        results["facebook"] = post_to_facebook(video, thumb, title, description)
        log("Night marathon on Facebook:", results["facebook"])
    except Exception as e:
        log("FACEBOOK FAILED (marathon):", e)
    finally:
        PORTRAIT[0] = None
    if youtube_ready() and extras.yt_extra_ok():
        try:
            yv = _fill_clip(video, os.path.join(WORK, "marathon_yt.mp4"), 1280, 720) if portrait else video
            if portrait:
                os.remove(video)
            results["youtube"] = post_to_youtube(yv, thumb, title, description, tags, lang)
            log("Night marathon on YouTube:", results["youtube"])
            try:
                extras.yt_add_to_playlist(results["youtube"], U["marathon_playlist"], lang)
            except Exception as e:
                log("  marathon playlist skipped:", str(e)[:120])
        except Exception as e:
            log("YouTube marathon skipped:", str(e)[:200])
    if not results:
        return False
    # kept as a 'compilation' (+ marathon), so nothing ever takes it for a normal story
    history.append({"date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "lang": lang,
                    "kind": "compilation", "marathon": True, "month": month, "title": title, **results})
    save_history(history)
    extras.telegram(f"🌙 {title} - পোস্ট হয়েছে ({len(clips)}টা গল্প)")
    return True


# ===================== v67: a video that WAS posted, but whose saving failed (9 Nov 2026)
# That night's log (GitHub hides every '1' in a log as '***'): the exact YouTube ids, and the Facebook id with its
# hidden 1s - the bot finds the real Facebook id itself (by the title, or by trying what the hidden 1s can be).
LOST_HINTS = {"2026-11-09@20": {"youtube": "TuWwZbD23Kc", "yt_short": "7hquKevToz8",
                                "facebook_masked": "224***668***93229704"}}


def _letters(t):
    """only the letters of a title (no emoji, spaces, '|', ':' or '#'), to find one title inside another"""
    return re.sub(r"[^\wঀ-৿ऀ-ॿ]", "", str(t or "")).lower()


def _story_keys(story):
    out = []
    for t in (story.get("title"), story.get("title_b")):
        k = _letters(re.sub(r"\s*\|.*$", "", str(t or "")))
        if len(k) >= 6 and k not in out:
            out.append(k)
    return out


def _not_a_story_video(t):
    return any(w in str(t) for w in ("সম্পূর্ণ গল্প", "पूरी कहानी", "#Shorts", "#shorts", "ম্যারাথন", "मैराथन"))


def _fb_find_posted(keys, at, masked=""):
    """the posted story video on the Facebook page -> (id, title): searched by its title among the page's latest
    videos (the longest one, uploaded around that time); else every id the hidden 1s ('***') can stand for"""
    page, token = env("FB_PAGE_ID"), env("FB_PAGE_TOKEN")
    if not (page and token and keys):
        return None, None
    try:
        r = requests.get(f"{extras.GRAPH}/{page}/videos", timeout=60, params={
            "fields": "id,title,created_time,length", "limit": 60, "access_token": token}).json()
        hits = []
        for v in r.get("data") or []:
            t = str(v.get("title") or "")
            if not t or _not_a_story_video(t) or not any(k in _letters(t) for k in keys):
                continue
            try:
                made = dt.datetime.fromisoformat(str(v.get("created_time"))[:19]).replace(tzinfo=dt.timezone.utc)
                if not (-dt.timedelta(hours=20) <= made - at <= dt.timedelta(hours=8)):
                    continue
            except ValueError:
                pass
            hits.append((float(v.get("length") or 0), str(v["id"]), t))
        if hits:
            _l, vid, t = max(hits)
            return vid, t
        if "error" in r:
            log("  repair: Facebook search -", str(r["error"].get("message"))[:120])
    except Exception as e:
        log("  repair: Facebook search skipped:", str(e)[:120])
    if masked and "***" in masked:
        import itertools
        bits = masked.split("***")
        for fill in itertools.product(("1", "11", "111"), repeat=len(bits) - 1):
            cand = bits[0] + "".join(f + b for f, b in zip(fill, bits[1:]))
            try:
                v = requests.get(f"{extras.GRAPH}/{cand}", params={"fields": "id,title", "access_token": token},
                                 timeout=30).json()
            except Exception:
                continue
            if v.get("id") and any(k in _letters(v.get("title")) for k in keys):
                return str(v["id"]), str(v.get("title") or "")
    return None, None


def _yt_find_posted(keys, hint):
    """(main video id, its title, the Short's id) on our YouTube channel"""
    if not youtube_ready():
        return hint.get("youtube"), None, hint.get("yt_short")
    try:
        hdr = extras.yt_token()
        if hint.get("youtube"):
            r = requests.get(f"{extras.YT}/videos", headers=hdr, timeout=30,
                             params={"part": "snippet", "id": hint["youtube"]}).json()
            t = next((str(x["snippet"].get("title") or "") for x in r.get("items") or []), None)
            return hint["youtube"], t, hint.get("yt_short")
        ch = requests.get(f"{extras.YT}/channels", headers=hdr, timeout=30,
                          params={"part": "contentDetails", "mine": "true"}).json()
        up = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        r = requests.get(f"{extras.YT}/playlistItems", headers=hdr, timeout=30,
                         params={"part": "snippet", "playlistId": up, "maxResults": 40}).json()
        main_id = title = short_id = None
        for x in r.get("items") or []:
            sn = x.get("snippet") or {}
            t, vid = str(sn.get("title") or ""), (sn.get("resourceId") or {}).get("videoId")
            if not vid or not any(k in _letters(t) for k in keys):
                continue
            if "#shorts" in t.lower():
                short_id = short_id or vid
            elif not main_id and not _not_a_story_video(t):
                main_id, title = vid, t
        return main_id, title, short_id
    except Exception as e:
        log("  repair: YouTube search skipped:", str(e)[:120])
        return hint.get("youtube"), None, hint.get("yt_short")


def _series_cast(story, special, theme, part, prev):
    """the same people main() keeps in the series memory (our fixed heroes; part 2+ = part 1's people + new)"""
    chars = [dict(c) for c in story.get("characters") or [] if isinstance(c, dict)]
    if special in SERIES_IDS:
        fixed = series_cast(special, theme, STATE.get("crossover") or (prev or {}).get("crossover"))
        names = {c["name"].lower(): c for c in fixed}
        chars = [names.get(str(c.get("name", "")).lower(), c) for c in chars]
        for b in fixed:
            if b["name"].lower() not in [str(c.get("name", "")).lower() for c in chars]:
                chars.append(b)
    setting = story.get("setting", "")
    if part >= 2 and prev:
        old = {str(c.get("name", "")).lower() for c in prev.get("characters") or []}
        chars = list(prev.get("characters") or []) + [c for c in chars if str(c.get("name", "")).lower() not in old]
        setting = prev.get("setting") or setting
    return chars, setting


def repair_lost_posts(history, now=None):
    """9 Nov 2026: the 8 PM video WAS posted, but saving to GitHub failed - its history entry, its map pin and its
    series memory (part 2 promised for Thursday) were lost. Every run first checks the stories written for the last
    days: a time that is over, with no history entry, but whose video IS on Facebook / YouTube -> its history entry
    and its series memory are written again and saved. Returns the repaired time slots."""
    if MOCK or DRY_RUN or env("REPAIR_LOST") == "0":
        return []
    plans = _jload(PLANS_FILE, {})
    if not isinstance(plans, dict):
        return []
    now = now or dt.datetime.now(extras.IST)
    saved = {h.get("slot") for h in history if h.get("slot") and not h.get("kind")}
    fixed = []
    for key in sorted(plans):
        plan = plans.get(key)
        if key in saved or "@" not in str(key) or not isinstance(plan, dict) or not isinstance(plan.get("story"), dict):
            continue
        try:
            d_, h_ = str(key).split("@")
            at = dt.datetime.fromisoformat(d_).replace(hour=int(h_), tzinfo=extras.IST)
        except ValueError:
            continue
        if not dt.timedelta(minutes=40) <= now - at <= dt.timedelta(days=4):
            continue                                 # its own run may still be going / too old
        story, hint = plan["story"], LOST_HINTS.get(key, {})
        keys = _story_keys(story)
        if not keys:
            continue
        at_utc = at.astimezone(dt.timezone.utc)
        fb_id, fb_title = _fb_find_posted(keys, at_utc, hint.get("facebook_masked", ""))
        yt_id, yt_title, yt_short = _yt_find_posted(keys, hint)
        if not fb_id and not yt_id:
            log(f"  {key}: no history entry and no video online - that story was not posted (nothing to repair)")
            continue
        st = plan.get("state") or {}
        lang = plan.get("lang") if plan.get("lang") in LANGS else "bn"
        L = LANGS[lang]
        part, total = int(plan.get("part") or 0), int(plan.get("total") or 0)
        prev = plan.get("prev") if isinstance(plan.get("prev"), dict) else None
        special, theme, fmt = plan.get("special"), plan.get("theme"), plan.get("fmt")
        cat = st.get("category") or plan.get("cat") or "gram"
        continues = bool(part) and part < total
        title = fb_title or yt_title or str(story.get("title", ""))
        when = at_utc.isoformat(timespec="minutes")
        series_id = (((prev or {}).get("series_id") or (prev or {}).get("created")) if part >= 2 else
                     (when if part == 1 else None))
        pn = str(part).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else str(part)
        tb = re.sub(r"\s*\|\s*(?:পর্ব|भाग).*$", "", str(story.get("title_b") or "")).strip()[:85]
        ma = str(story.get("mystery_answer", 0) or 0)[:1]
        rec = {"date": when, "lang": lang, "slot": key, "pending_comments": [],
               "source": st.get("source_name") or (prev or {}).get("source") or None,
               "idea_used": st.get("idea_used"), "trend_used": st.get("trend_used"), "category": cat, "question_post": None,
               "title_b": (tb + (f" | {L['part'].format(n=pn)}" if part else "")) if tb else None,
               "theme": theme, "format": fmt, "part": part, "continues": continues, "series_id": series_id,
               "title": title, "festival": plan.get("festival"), "special": special,
               "viewer_story_id": (plan.get("viewer") or {}).get("id") if isinstance(plan.get("viewer"), dict) else None,
               "classic_id": (plan.get("classic") or [None])[0] if special == "classic" and plan.get("classic") else None,
               "episode_summary": str(story.get("episode_summary", ""))[:400] if special == "karna" else None,
               "karna_origin": True if special == "karna" else None, "hidden": False,
               "mystery_answer": int(ma) if ma.isdigit() else 0, "repaired": True}
        for k_, v_ in (("facebook", fb_id), ("youtube", yt_id), ("yt_short", yt_short)):
            if v_:
                rec[k_] = v_
        try:                                         # its pin on the ghost map
            dk = story_district(story)
            if dk in DISTRICT and os.path.exists(MAP_JSON) and env("GHOST_MAP") != "0":
                items = _jload(MAP_JSON, [])
                items = items if isinstance(items, list) else []
                pin = _pin(title, dk, lang, fb_id, yt_id, at.date().isoformat(), HORROR_CATS.get(cat, {}).get("bn", ""))
                if not any((pin["fb"] and x.get("fb") == pin["fb"]) or (pin["yt"] and x.get("yt") == pin["yt"])
                           for x in items):
                    items.append(pin)
                    _jsave(MAP_JSON, items[-3000:])
                rec["district"] = dk
        except Exception as e:
            log("  repair: map pin skipped:", str(e)[:100])
        later = [h for h in history if str(h.get("date") or "") > when and not h.get("kind")
                 and (h.get("category") == cat)]
        if continues or part >= 2:                   # the series memory - unless this category has gone on since
            cur = extras.series_all(NEXT_PART).get(str(cat))
            if later:
                log(f"  repair: '{cat}' has had a newer story since - its series memory is left as it is")
            elif continues and (not cur or str(cur.get("updated") or cur.get("created") or "") < when or
                                (cur.get("series_id") == series_id and int(cur.get("done") or 0) < part)):
                m = re.search(r"#\s*([০-৯0-9]+)", title)
                case_no = (int(m.group(1).translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))) if m and special in
                           SERIES_IDS else (prev or {}).get("case_no"))
                chars, setting = _series_cast(story, special, theme, part, prev)
                last_sc = story["scenes"][-1] if story.get("scenes") else {}
                extras.series_put(NEXT_PART, cat, {
                    "created": (prev or {}).get("created") or at_utc.isoformat(),
                    "category": cat, "lang": lang, "theme": theme, "fmt": fmt, "special": special,
                    "title": (prev or {}).get("title") or re.sub(r"\s*\|.*$", "", title).strip(),
                    "done": part, "total": total, "series_id": series_id, "case_no": case_no,
                    "summary": (((prev or {}).get("summary") or "") + f"\nPart {part}: " + str(story.get("summary", "")))[-4000:],
                    "last_lines": " / ".join(str(ln.get("text", "")) for ln in (last_sc.get("lines") or [])[-4:]),
                    "outline": st.get("outline") or plan.get("outline") or (prev or {}).get("outline", ""),
                    "characters": chars, "setting": setting,
                    "source": st.get("source_name", "") or (prev or {}).get("source", "")})
                data = extras.series_all(NEXT_PART)  # 'updated' = when it was really posted, so the next part
                data[str(cat)]["updated"] = at_utc.isoformat()   # comes on the category's next day as promised
                with open(NEXT_PART, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=1)
                log(f"  repair: series memory back - part {part + 1} of {total} comes on '{cat}' day")
            elif not continues and cur and cur.get("series_id") == series_id:
                extras.series_put(NEXT_PART, cat, None)
        if not continues and special in SERIES_BIBLE:
            try:
                bible_add(special, title, story.get("episode_summary") or str(story.get("summary", ""))[:300])
            except Exception as e:
                log("  repair: series bible skipped:", str(e)[:100])
        pos = len(history)
        while pos > 0 and str(history[pos - 1].get("date") or "") > when:
            pos -= 1
        history.insert(pos, rec)
        saved.add(key)
        fixed.append(key)
        log(f"REPAIRED {key}: '{title}' was posted (Facebook {fb_id or '-'}, YouTube {yt_id or '-'}) but not saved "
            f"- its history entry is back")
    if fixed:
        save_history(history)
        try:
            cases_page(history)
        except Exception:
            pass
        push_now([HISTORY, NEXT_PART, MAP_DIR, BIBLE_FILE], "lost save repaired: " + ", ".join(fixed))
        try:
            extras.telegram("🛠️ আগের run-এর হারানো হিসেব ঠিক করা হয়েছে: " + ", ".join(fixed) +
                            " (ভিডিও পোস্ট হয়েছিল, শুধু GitHub-এ লেখা হয়নি)")
        except Exception:
            pass
    return fixed


# ===================== v68: tomorrow's stories at night, YOUR thumbnail from Telegram, better thumbnails,
# ===================== the Sunday report and the YouTube podcast (your wishes of 9 Nov 2026)
from contextlib import contextmanager

TITLE_LIST = os.path.join(HERE, "assets", "title_list.json")       # which days' titles were sent to you, when
USER_THUMBS = os.path.join(HERE, "assets", "user_thumbs")           # the thumbnails you sent on Telegram
UT_INDEX = os.path.join(USER_THUMBS, "index.json")
THUMB_PRE = os.path.join(HERE, "assets", "thumb_base")              # today's thumbnail pictures, made in the morning
WEEKLY_FILE = os.path.join(HERE, "assets", "weekly_report.json")
PODCAST_FILE = os.path.join(HERE, "assets", "podcast.json")
SLOT_NO = {NOON: "1", EVENING: "2"}
SLOT_BN = {NOON: "দুপুর ২টো", EVENING: "রাত ৮টা"}
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


@contextmanager
def pretend_now(at):
    """While TOMORROW's stories are written at night: every 'what day is it' in main.py and extras.py (all ask with a
    time zone) answers as if it were `at` - so tomorrow's programme, festival, moon and series part are chosen.
    The log clock (asked without a time zone) stays real."""
    real = dt.datetime
    shift = at - real.now(dt.timezone.utc)

    class _Now(real):
        @classmethod
        def now(cls, tz=None):
            return real.now(tz) if tz is None else real.now(tz) + shift

    dt.datetime = _Now
    try:
        yield
    finally:
        dt.datetime = real


def _slot_time(key):
    d_, h_ = str(key).split("@")
    return dt.datetime.fromisoformat(d_).replace(hour=int(h_), tzinfo=extras.IST)


def _plan_title(plan):
    """the title as you will see it (series name + part)"""
    story = plan.get("story") or {}
    lang = plan.get("lang") if plan.get("lang") in LANGS else "bn"
    L = LANGS[lang]
    t = re.sub(r"\s*\|.*$", "", str(story.get("title", ""))).strip()
    sp = plan.get("special")
    if sp in SERIES_IDS:                           # the case number exactly as the video will count it
        prev = plan.get("prev") if isinstance(plan.get("prev"), dict) else {}
        try:
            n = prev.get("case_no") or 1 + sum(1 for h in load_history() if h.get("special") == sp
                                               and not (h.get("part") or 0) > 1
                                               and (sp != "karna" or h.get("lang") == lang))
            t = f"{L[sp].format(n=n)}: {no_series_name(t, sp)}"
        except Exception:
            t = f"{L[sp].split(' #')[0]}: {no_series_name(t, sp)}"
    part = int(plan.get("part") or 0)
    if part:
        t += f" | {L['part'].format(n=str(part).translate(BN_DIGITS) if lang == 'bn' else part)}"
    return t


def _story_cast(plan):
    """the people as the video will show them (our heroes always with their fixed looks)"""
    story = dict(plan.get("story") or {})
    chars, setting = _series_cast(story, plan.get("special"), plan.get("theme"), int(plan.get("part") or 0),
                                  plan.get("prev") if isinstance(plan.get("prev"), dict) else None)
    story["characters"], story["setting"] = chars, setting
    return story


def thumb_plan(story, cast, special, cat):
    """The thumbnail picture of a story - YOUR formula (7 Nov 2026) filled with this story's ghost, place and
    moment. Returns (prompt, formula, hero, ghost's name, the story's thumbnail idea)."""
    ti = story.get("thumbnail_image") or {}
    if isinstance(ti, str):
        ti = {"action": ti}
    ghost = ascii_text(ti.get("ghost", ""))
    ghost_names = [c["name"] for c in cast.chars.values() if c["kind"].startswith("ghost")]
    hero = ti.get("hero") or next((n for n in (ti.get("characters") or []) if n not in ghost_names), "")
    gname = ti.get("second") or (ghost_names[0] if ghost_names else "")

    def describe(n):
        c = cast.find(n) if n else None
        if c and c["kind"].startswith("ghost"):
            return f"{ghost or c['look']} ghost"
        return f"{c['name']} ({c['look']})" if c else n
    t_prompt = extras.poster_prompt("horror", {**ti, "hero": hero, "second": gname}, describe, "", cast.setting)
    tkind = extras.thumb_kind("horror", special if special in ("karna",) else cat, bool(story.get("true_label")))
    if env("POSTER_STYLE") not in ("old", "words"):   # YOUR thumbnail formula (7 Nov 2026)
        subj = describe(gname) if gname else (ghost or "a terrifying ghost")
        if tkind == "h_closeup":
            subj = f"the face of {subj}"
        t_prompt = extras.user_thumb_prompt(tkind, subj, ti.get("place") or cast.setting,
                                            ti.get("moment") or ti.get("action") or "")
    if cartoon25d_on():
        try:
            import cartoon25d
            t_prompt = f"{cartoon25d.CARTOON25D_THUMB_STYLE}. {t_prompt}"
        except Exception:
            pass
    return t_prompt, tkind, hero, gname, ti


def _thumb_small(plan_or_story, part, special, lang, true_label):
    L = LANGS[lang]
    series_bn = series_label(special, L)
    pn = str(part).translate(BN_DIGITS) if lang == "bn" else str(part)
    return " · ".join(x for x in (extras.TRUE_LABEL.get(lang, extras.TRUE_LABEL["bn"]) if true_label else "",
                                  series_bn or "", L["part"].format(n=pn) if part else "") if x)


# ----------------------------------------------------------------- Telegram helpers
def tg_photo(path, caption):
    tok = env("TELEGRAM_BOT_TOKEN")
    cid = extras.tg_chat_id(tok) if tok else None
    if MOCK or not (tok and cid and os.path.exists(path)):
        return False
    try:
        with open(path, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{tok}/sendPhoto", timeout=60,
                              data={"chat_id": cid, "caption": caption[:1000]}, files={"photo": f})
        return r.ok
    except Exception as e:
        log("  Telegram picture not sent:", str(e)[:100])
        return False


def _tg_text(text):
    if MOCK:
        log("  [Telegram] " + text.replace("\n", " / ")[:300])
        return True
    return extras.telegram(text)


# ----------------------------------------------------------------- 1) tomorrow's stories at night + the title list
def write_tomorrow(history, day=None):
    """YOUR WISH (9 Nov 2026): right after the 8 PM video, TOMORROW's 2 PM and 8 PM stories are written (as if it
    were tomorrow morning - tomorrow's programme, festival, moon and series part) and their titles come to you on
    Telegram by 9 PM:  1 = 2 PM, 2 = 8 PM. A picture you send with '1' / '2' becomes that video's thumbnail.
    (If this fails, the morning run writes them as before and sends the list then.)"""
    if DRY_RUN or (env("NIGHT_WRITE") == "0" and env("MODE") != "write"):
        return []
    now = dt.datetime.now(extras.IST)
    day = day or (now + dt.timedelta(days=1)).date()
    at = dt.datetime(day.year, day.month, day.day, 6, 30, tzinfo=extras.IST)
    if not MOCK:
        try:                                         # stories you sent on Telegram until now
            creator_inbox(bot_status)
        except Exception as e:
            log("  Telegram stories not read:", str(e)[:120])
    hist2, done = list(history), []
    for h in (NOON, EVENING):
        key = f"{day.isoformat()}@{h}"
        plan = load_plan(key)
        if not plan:
            log(f"=== Writing TOMORROW's story for {SLOT_BN[h]} ({key}) ===")
            STATE.clear()
            SCRIPTS.clear()
            global LONG_MIN
            arm_ = length_arm(day.isoformat(), h, history)
            if not os.environ.get("HORROR_MINUTES"):
                LONG_MIN = SLOT_MINUTES.get(h, LONG_MIN)     # (v113: the night writing run too: about 20 minutes)
            if arm_:
                LONG_MIN = minutes_for(arm_, SLOT_MINUTES.get(h, LONG_MIN))
                STATE["len_arm"] = arm_
                log(f"  length test: this story is {'SHORT' if arm_ == 'short' else 'LONG'} ({LONG_MIN:.0f} min)")
            try:
                with pretend_now(at):
                    plan = choose_and_write(h, hist2)
                plan = json.loads(json.dumps(plan, ensure_ascii=False, default=list))
                save_plan(key, plan)
                push_now([PLANS_FILE, MY_STORIES], f"story written for {key}")
            except Exception as e:
                log(f"  tomorrow's story for {key} not written now ({str(e)[:200]}) - the morning run writes it")
                continue
        # Build & commit Realistic Cinematic Painted 2D shots right in the 2 AM write run (CF1 -> CF2 -> Agnes AI)
        if plan and env("WRITE_BUILD_ASSETS") != "0":
            try:
                if cartoon25d_on():
                    log(f"=== 2 AM Realistic Cinematic 2D Shot Builder for {SLOT_BN[h]} ({key}) ===")
                    rep_cs = _build_plan_cinematic_shots(plan, key, max_new=int(env("PREP_MAX_IMAGES") or 68))
                    if rep_cs:
                        log(f"  2 AM Cinematic shots ready for {key}: {rep_cs['made']} new, {rep_cs['hits']} cached, {rep_cs['missing']} remaining")
                        push_now([CINEMATIC_SHOTS_DIR], f"cinematic 2D shots written for {key}")
                else:
                    log(f"=== 2 AM Painted 2D Asset Builder for {SLOT_BN[h]} ({key}) ===")
                    rep_2d = _build_plan_painted2d_assets(plan, key, max_new=int(env("PREP_MAX_IMAGES") or 45))
                    if rep_2d:
                        st_2d = rep_2d.get("stats") or {}
                        log(f"  2 AM Painted 2D assets ready for {key}: {len(rep_2d.get('characters', {}))} chars, "
                            f"{rep_2d.get('backgrounds_count', 0)} bgs, {rep_2d.get('props_count', 0)} props - stats: {st_2d}")
                        push_now([os.path.join(ASSETS, "characters"), os.path.join(ASSETS, "painted2d_prep")],
                                 f"painted 2D assets written for {key}")
            except Exception as e_2d:
                log(f"  2 AM visual asset build note ({key}):", str(e_2d)[:160])
        done.append(key)
        hist2.append({"theme": plan.get("theme"), "title": plan["story"].get("title"), "lang": plan.get("lang"),
                      "category": plan.get("cat"), "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
                      "viewer_names": [p[0] for p in ((plan.get("state") or {}).get("viewer_names") or [])]})
    send_title_list(day.isoformat())
    return done


def write_day_stories(history):
    """v110 (your wish, 17 Nov 2026): a run of its own at 2 AM (cron-job.org, Request body
    {"ref":"main","inputs":{"mode":"write"}}) writes the day's 2 PM and 8 PM stories - nothing else: no voice, no
    video, no post. They are saved in the repo; the morning teaser run and the 2 PM / 8 PM runs use them as they
    are. The titles (with what to write on your thumbnails) come to you on Telegram."""
    now = dt.datetime.now(extras.IST)
    day = (now + dt.timedelta(days=1)).date() if now.hour >= 18 else now.date()   # (started before midnight: tomorrow)
    log(f"=== WRITING RUN: the stories of {day.isoformat()} (2 PM and 8 PM) - nothing is posted ===")
    done = write_tomorrow(history, day=day)
    plans = _jload(PLANS_FILE, {})
    for h in (NOON, EVENING):
        k = f"{day.isoformat()}@{h}"
        p = plans.get(k) if isinstance(plans, dict) else None
        log(f"  {SLOT_BN[h]}: " + (f"'{_plan_title(p)}' saved" if isinstance(p, dict) and p.get("story") else
                                   "NOT written - the morning run will write it"))
    if len(done) < 2 and not MOCK:
        _tg_text(f"⚠️ রাতের লেখার run: {2 - len(done)}টা গল্প লেখা যায়নি - সকালের run সেটা লিখবে।")
    return done


def cartoon_prep_run():
    """Night/3:30 AM Backup Painted 2D Asset Builder (mode=assets):
    1) If the 2:00 AM write run missed a story, writes the missing story first.
    2) Checks whether all Painted 2D characters, empty backgrounds, and transparent props for both
       2 PM & 8 PM stories are already complete — if already complete, skips cleanly in seconds!
    3) Otherwise builds ONLY the missing assets using CF Account 1 -> CF Account 2 -> Agnes AI."""
    import painted2d_studio as P2D
    now = dt.datetime.now(extras.IST)
    day = (now + dt.timedelta(days=1)).date() if now.hour >= 18 else now.date()
    is_backup = env("EVENT") == "schedule"
    log(f"=== PAINTED 2D ASSET RUN{' (3:30 AM backup check)' if is_backup else ''}: "
        f"the stories of {day.isoformat()} - nothing is posted ===")

    # Step 1: If 2 AM didn't finish writing today's stories, write the missing ones now!
    missing_plans = [h for h in (NOON, EVENING) if not load_plan(f"{day.isoformat()}@{h}")]
    if missing_plans and env("ASSETS_WRITE_MISSING") != "0":
        log(f"  {len(missing_plans)} story plan(s) missing from 2 AM run - writing missing story + assets now...")
        try:
            write_tomorrow(load_history(), day=day)
        except Exception as e_w:
            log("  missing-story fallback write note:", str(e_w)[:160])

    # Step 2: Build ONLY missing realistic cinematic 2D shots (skipping any slot already posted today!)
    hist_now = load_history()
    saved, notes, skipped = [], [], 0
    use_cine = cartoon25d_on()
    for h in (NOON, EVENING):
        key = f"{day.isoformat()}@{h}"
        if extras.slot_done(hist_now, key) or (day == now.date() and h == NOON and now.hour >= 11):
            skipped += 1
            log(f"  {SLOT_BN[h]} ({key}): already posted / past - skipping to save quota for upcoming story!")
            continue
        plan = load_plan(key)
        if not plan:
            log(f"  {SLOT_BN[h]}: no story written yet - nothing to make")
            notes.append(f"{SLOT_BN[h]}: গল্প এখনও লেখা হয়নি")
            continue
        if use_cine:
            chk = _cinematic_shots_missing(plan, key)
            if chk["complete"]:
                skipped += 1
                log(f"  {SLOT_BN[h]} ({key}): all {chk['total']} cinematic 2D shots already complete - skipping!")
                continue
            log(f"  {SLOT_BN[h]} ({key}): {len(chk['missing'])}/{chk['total']} cinematic 2D shots missing - building now...")
            try:
                rep = _build_plan_cinematic_shots(plan, key, max_new=int(env("PREP_MAX_IMAGES") or 68))
                if rep:
                    saved.append(key)
                    notes.append(
                        f"{SLOT_BN[h]}: '{rep['title']}' - মোট সিনেমাটিক শট {rep['total_shots']}টা "
                        f"(নতুন {rep['made']}, ক্যাশ {rep['hits']}, বাকি {rep['missing']})"
                    )
            except Exception as e:
                log(f"  {key}: cinematic shots failed ({str(e)[:200]})")
                notes.append(f"{SLOT_BN[h]}: শট তৈরিতে সমস্যা ({str(e)[:80]})")
        else:
            special = plan.get("special") or ""
            fixed = [str(c.get("name", "")).lower() for c in (series_cast(special, "") or []) if isinstance(c, dict)]
            chk = P2D.story_assets_missing(_story_cast(plan), ASSETS, CHAR_CACHE, slot_key=key, series_names=fixed)
            if chk["complete"]:
                skipped += 1
                log(f"  {SLOT_BN[h]} ({key}): already 100% complete from 2 AM run - skipping!")
                continue
            try:
                rep = _build_plan_painted2d_assets(plan, key, max_new=int(env("PREP_MAX_IMAGES") or 60))
                if rep:
                    saved.append(key)
                    st = rep.get("stats") or {}
                    notes.append(
                        f"{SLOT_BN[h]}: '{rep['title']}' - চরিত্র {len(rep['characters'])}টা "
                        f"(নতুন ছবি {st.get('images_made', 0)}, ব্যাকগ্রাউন্ড {st.get('bg_made', 0)}, "
                        f"প্রপস {st.get('props_made', 0)}, ক্যাশ {st.get('cache_hits', 0) + st.get('bg_hits', 0)})"
                    )
            except Exception as e:
                log(f"  {key}: painted 2D assets failed ({str(e)[:200]})")
                notes.append(f"{SLOT_BN[h]}: অ্যাসেট তৈরিতে সমস্যা ({str(e)[:80]})")
    if saved:
        push_paths = [CINEMATIC_SHOTS_DIR] if use_cine else [os.path.join(ASSETS, "characters"), os.path.join(ASSETS, "painted2d_prep")]
        push_now(push_paths, f"{'cinematic 2D shots' if use_cine else 'painted 2D assets'} for {day.isoformat()}")
    if skipped == 2 and not saved:
        log("  2 AM run already completed both stories and all Painted 2D assets - 3:30 AM backup had nothing to do.")
    if not MOCK and notes:
        _tg_text("🎨 রাতের পেইন্টেড ২ডি অ্যাসেট তৈরি:\n" + "\n".join(notes))
    return saved


def chatgpt_prompt(plan, tall=False):
    """what you paste into ChatGPT for this story's thumbnail picture (your formula, this story's ghost and place)"""
    story = _story_cast(plan)
    t_prompt = thumb_plan(story, Cast(story), plan.get("special"), plan.get("cat"))[0]
    if tall:
        t_prompt = re.sub(r"16\s*:\s*9\s*landscape|landscape\s*16\s*:\s*9|16\s*:\s*9", "9:16 tall portrait", t_prompt)
        t_prompt = re.sub(r"\bwide landscape\b|\blandscape\b", "tall portrait", t_prompt)
        return (t_prompt + " Make it ONE photorealistic image in tall portrait format (9:16, for a phone screen): the "
                "ghost and the main person in the middle, empty dark space in the top third for big words. Keep the "
                "faces away from the very top and bottom edges.")
    return (t_prompt + " Make it ONE photorealistic image in wide landscape format (16:9). Keep the faces away from "
            "the very top and bottom edges.")


def thumb_text_for(plan):
    """v106: the words for YOUR thumbnail - the same words the bot would put on it (big line + small line)"""
    story = _story_cast(plan)
    lang = plan.get("lang") if plan.get("lang") in LANGS else "bn"
    big = extras.thumb_words(story, _plan_title(plan))
    try:
        small = _thumb_small(plan, int(plan.get("part") or 0), plan.get("special"), lang, bool(story.get("true_label")))
    except Exception:
        small = ""
    return str(big or "").strip(), str(small or "").strip()


CHANGE_FILE = os.path.join(HERE, "assets", "change_requests.json")
TASTE_FILE = os.path.join(HERE, "assets", "taste.json")


def taste_rule():
    """v115: the stories YOU threw away and what you asked for instead - every new story learns from them"""
    tf = _jload(TASTE_FILE, {})
    rej = (tf.get("rejected") or [])[-8:] if isinstance(tf, dict) else []
    if not rej:
        return ""
    rows = [f"- '{r.get('title', '')}'" + (f" (about: {r.get('about', '')[:140]})" if r.get("about") else "")
            + (f" -> he asked: {r['wish']}" if r.get("wish") else "") for r in rej]
    return ("\nTHE OWNER'S TASTE (learn from it): he REJECTED these stories - do not write anything like them; follow "
            "what he asked for instead:\n" + "\n".join(rows) + "\n")


# ----------------------------------------------------------------- v117: the stories YOU like, as the pattern
STYLE_DIR = os.path.join(HERE, "assets", "style_samples")
STYLE_FILE = os.path.join(HERE, "assets", "style_model.json")


def style_samples():
    """the recordings you gave as 'stories must be like this': assets/style_samples/* and assets/style_sample*.mp3"""
    out = []
    for d_, pat in ((STYLE_DIR, "*"), (os.path.join(HERE, "assets"), "style_sample*")):
        out += [p for p in glob.glob(os.path.join(d_, pat))
                if p.lower().endswith((".mp3", ".m4a", ".ogg", ".oga", ".wav", ".opus", ".aac"))]
    return sorted(set(out))


def style_inbox():
    """v117: a long audio story you send on Telegram with the word 'ধাঁচ' (or 'style') in its caption is kept as a
    pattern (Telegram lets a bot fetch files up to 20 MB). 'ধাঁচ মুছে দাও' forgets all patterns."""
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    if MOCK or DRY_RUN or not tok or not chat or env("STYLE_MODEL") == "0":
        return 0
    r = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates",
                     params={"allowed_updates": json.dumps(extras.TG_UPDATES)}, timeout=30).json()
    sm = _jload(STYLE_FILE, {})
    sm = sm if isinstance(sm, dict) else {}
    seen, got, changed = set(sm.get("seen") or []), 0, False
    for u in r.get("result") or []:
        m, uid = u.get("message") or {}, u.get("update_id")
        if uid in seen or str((m.get("chat") or {}).get("id")) != str(chat):
            continue
        txt = str(m.get("text") or m.get("caption") or "").strip()
        if re.search(r"ধাঁচ\s*আবার|ধাঁচ\s*রিফ্রেশ|/style_refresh|style\s*refresh", txt, re.I):
            seen.add(uid)                             # V8: the per-recording blueprints are made again (no re-listening)
            for v_ in (sm.get("samples") or {}).values():
                if isinstance(v_, dict):
                    v_.pop("profile", None)
            changed = True
            _tg_text("🔄 প্রতিটা নমুনা গল্পের আলাদা ধাঁচ আবার তৈরি হবে (পরের run-এ)। নতুন নমুনা থাকলে সেটাও শিখবে।")
            continue
        if re.search(r"ধাঁচ\s*মুছে|style\s*delete", txt, re.I):
            seen.add(uid)
            for p in style_samples():
                os.remove(p)
            sm.update(samples={}, rule="", steps=[], tg_files={})
            changed = True
            _tg_text("🗑️ গল্পের ধাঁচের সব নমুনা মুছে দিলাম। নতুন পাঠালে আবার শিখবে।")
            continue
        f_ = m.get("audio") or m.get("document") or m.get("voice") or {}
        if not f_.get("file_id") or not re.search(r"ধাঁচ|ধাচ|style", txt, re.I):
            continue
        seen.add(uid)
        changed = True
        if int(f_.get("file_size") or 0) > 20 * 1024 * 1024:
            _tg_text("⚠️ ফাইলটা ২০ MB-এর বেশি, Telegram bot-কে এত বড় ফাইল নিতে দেয় না। ছোট করে (৩২ kbps mono) পাঠান, "
                     "অথবা GitHub-এ assets ফোল্ডারে style_sample নামে upload করুন।")
            continue
        try:
            info = requests.get(f"https://api.telegram.org/bot{tok}/getFile", params={"file_id": f_["file_id"]},
                                timeout=30).json()
            fp = (info.get("result") or {}).get("file_path")
            data = requests.get(f"https://api.telegram.org/file/bot{tok}/{fp}", timeout=300).content
            os.makedirs(STYLE_DIR, exist_ok=True)
            ext = os.path.splitext(str(f_.get("file_name") or fp or "a.mp3"))[1] or ".mp3"
            with open(os.path.join(STYLE_DIR, f"tg{uid}{ext}"), "wb") as w:
                w.write(data)
            sm.setdefault("tg_files", {})[f"tg{uid}{ext}"] = f_["file_id"]   # V8: id only in the public repo
            got += 1
        except Exception as e:
            log("  style sample not downloaded:", str(e)[:100])
    if changed:
        sm["seen"] = sorted(seen)[-300:]
        _jsave(STYLE_FILE, sm)
        push_now([STYLE_FILE], "style samples noted (the audio itself stays private)")
    if got:
        _tg_text(f"🎧 আপনার পাঠানো {got}টা গল্প পেয়েছি। bot এখন এটা মন দিয়ে শুনে গল্পের ধাঁচ শিখবে, শেখা হলে জানাবে।")
    return got


STYLE_LISTEN = (
    "You are a story editor studying how a well-loved BENGALI AUDIO HORROR STORY (or a few short ones in a row) is "
    "BUILT - this is part {n} of {k} of one recording (about {mins} minutes; parts overlap a little). The channel "
    "owner said: 'stories must be exactly like this - this style, this plotting, built step by step like this'. "
    "Listen to ALL of it carefully. You study the CRAFT only: never write out its sentences (no quote longer than "
    "6 words), and its plots, people and places will NOT be reused. For every story (or piece of one) you hear, "
    "answer in English:\n"
    "- where it starts and ends in this part (minute:second), its length so far, whether it started/ended here\n"
    "- WHO tells it and how (narrator kind, first/third person, how the narrator talks to the listener)\n"
    "- THE OPENING: what the first 60-90 seconds do, exactly, step by step (no quotes)\n"
    "- THE STEPS: the story as numbered beats, each with its minute mark and what that beat DOES for the listener "
    "(e.g. sets an ordinary life, a small wrong thing, a warning ignored, a second sign, ...)\n"
    "- HOW FEAR GROWS: what is shown/hidden when, how long before the first real scare, how scares get bigger\n"
    "- TALK: share of dialogue vs narration, how people speak (village, city, old, young), humour or warmth used\n"
    "- SOUND: music/effects, silences, where they come, how scene changes are heard\n"
    "- THE TURN, THE REVEAL AND THE ENDING: how the truth comes out, how it ends, the last 30 seconds\n"
    "- what makes it gripping (concrete craft), and anything that is weak\n"
    "Answer ONLY JSON: {{\"stories\": [{{\"start\": \"mm:ss\", \"end\": \"mm:ss\", \"complete\": true/false, "
    "\"narrator\": \"\", \"opening\": \"\", \"beats\": [\"mm:ss - what it does\"], \"fear\": \"\", \"talk\": \"\", "
    "\"sound\": \"\", \"turn_and_ending\": \"\", \"grip\": \"\", \"weak\": \"\"}}]}}")

STYLE_MERGE = (
    "Below are a story editor's notes on recordings of Bengali audio horror stories that the channel owner LOVES "
    "and wants every new story to follow ('this style, this plotting, step by step like this'). Turn them into ONE "
    "practical blueprint for our writer, who writes ONE complete {mins}-minute story each time.\n"
    "- STEPS: the shared step-by-step build of these stories as 8-12 ordered steps, each with the share of the "
    "story's length (percent, adding up to 100) and exactly what that step must do for the listener. Scale short "
    "stories' timing up to {mins} minutes by STRETCHING THE LIVED MOMENTS, not by adding events.\n"
    "- CRAFT: 10-16 concrete rules of how they are told (narrator voice, opening, how fear grows, dialogue, sound, "
    "scene changes, the reveal, the ending, the last line).\n"
    "- VARIETY: the different ways these stories differ from each other (so the writer can vary, not clone one).\n"
    "- AVOID: what these stories never do.\n"
    "- bn_summary: 6-10 short lines in simple BENGALI for the owner: what the bot learnt (the steps in plain words).\n"
    "Nothing of their plots, names, places or sentences goes into the blueprint - only how they are BUILT.\n"
    "Answer ONLY JSON: {{\"steps\": [{{\"pct\": 10, \"do\": \"\"}}], \"craft\": [\"\"], \"variety\": [\"\"], "
    "\"avoid\": [\"\"], \"bn_summary\": [\"\"]}}\nNOTES:\n{notes}")


def _gem_audio(prompt, mp3):
    """Gemini LISTENS to an mp3 (a text model - not the voice limit); returns JSON or None"""
    import base64
    key = env("GEMINI_API_KEY")
    body = {"contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "audio/mp3", "data":
                                                                         base64.b64encode(open(mp3, "rb").read()).decode()}}]}],
            "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}}
    for model in gemini_models(key)[:3] + extras.helper_models(key)[:2]:
        if model in TEXT_DAY_OUT:
            continue
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=600)
            if r.ok:
                parts_ = r.json()["candidates"][0]["content"]["parts"]
                j = extras.load_json_loose("".join(p_.get("text", "") for p_ in parts_ if not p_.get("thought")))
                if j:
                    return j
            log(f"  style listening: {model} {r.status_code}")
        except Exception as e:
            log(f"  style listening: {model} {str(e)[:80]}")
    return None


def style_teacher():
    """v117 (your wish, 19 Nov 2026: 'listen to this story well - stories must be like this, this style, this
    plotting, step by step like this'): Gemini LISTENS to every recording you gave (in 12-minute parts), writes down
    how each story is built, and makes ONE blueprint (steps with their share of the length, craft rules, variety,
    what to avoid). Once per recording; the blueprint goes to every story's writer and editor. Returns True if new."""
    if MOCK or not env("GEMINI_API_KEY") or env("STYLE_MODEL") == "0":
        return False
    sm = _jload(STYLE_FILE, {})
    sm = sm if isinstance(sm, dict) else {}
    done = sm.setdefault("samples", {})
    for name_, fid_ in (sm.get("tg_files") or {}).items():   # V8: a recording not learnt yet comes back from Telegram
        if name_ not in done and not os.path.exists(os.path.join(STYLE_DIR, name_)):
            os.makedirs(STYLE_DIR, exist_ok=True)
            _tg_file(env("TELEGRAM_BOT_TOKEN"), fid_, os.path.join(STYLE_DIR, name_))
    for p in style_samples():                         # V8: a changed file (same name, new content) is learnt again
        h_ = _file_sha1(p)
        d_ = done.get(os.path.basename(p))
        if isinstance(d_, dict) and h_:
            if d_.get("sha1") and d_["sha1"] != h_:
                done.pop(os.path.basename(p), None)
                log(f"  style: {os.path.basename(p)} has changed - it is studied again")
            else:
                d_["sha1"] = h_
    new = [p for p in style_samples() if os.path.basename(p) not in done]
    if not new:
        made_ = style_profiles(sm)                     # V8: one assistant per recording (also for older ones)
        _jsave(STYLE_FILE, sm)
        if made_:
            push_now([STYLE_FILE], "story style: one blueprint per recording")
        return bool(made_)
    os.makedirs(WORK, exist_ok=True)
    for p in new[:2]:                                 # (two recordings a run at most)
        try:
            secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                         p], capture_output=True, text=True).stdout.strip() or 0)
        except Exception:
            secs = 0
        if secs < 60:
            done[os.path.basename(p)] = {"notes": [], "why": "too short"}
            continue
        part, step = 12 * 60, 11.5 * 60
        starts = [int(s * step) for s in range(int(max(0, secs - 60) // step) + 1)]
        notes = []
        for n, st_ in enumerate(starts):
            mp3 = os.path.join(WORK, f"style_part{n}.mp3")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(st_), "-t", str(part), "-i", p, "-ac", "1",
                            "-ar", "16000", "-b:a", "32k", mp3], check=True)
            j = _gem_audio(STYLE_LISTEN.format(n=n + 1, k=len(starts), mins=int(min(part, secs - st_) // 60)), mp3)
            os.remove(mp3)
            if isinstance(j, dict) and j.get("stories"):
                notes.append({"from_min": st_ // 60, "stories": j["stories"]})
            log(f"  style: listened to part {n + 1}/{len(starts)} of {os.path.basename(p)}")
        if not notes:
            log("  style: nothing understood from", os.path.basename(p), "- tried again next run")
            continue
        done[os.path.basename(p)] = {"notes": notes, "mins": round(secs / 60), "on": dt.date.today().isoformat(),
                                     "sha1": _file_sha1(p)}
    allnotes = [n_ for v in done.values() for n_ in (v.get("notes") or [])]
    if not allnotes:
        _jsave(STYLE_FILE, sm)
        return False
    txt = _gem_call(STYLE_MERGE.format(mins=int(LONG_MIN), notes=json.dumps(allnotes, ensure_ascii=False)[:120000]),
                    json_mode=True, temp=0.3, max_tokens=12000)
    bp = extras.load_json_loose(txt or "")
    if not (isinstance(bp, dict) and bp.get("steps")):
        _jsave(STYLE_FILE, sm)
        return False
    sm.update(steps=bp.get("steps") or [], craft=bp.get("craft") or [], variety=bp.get("variety") or [],
              avoid=bp.get("avoid") or [], bn_summary=bp.get("bn_summary") or [], made=dt.date.today().isoformat())
    try:
        style_profiles(sm)                             # V8: and one blueprint per recording, to pick from per story
    except Exception as e:
        log("  style profiles skipped:", str(e)[:120])
    _jsave(STYLE_FILE, sm)
    push_now([STYLE_FILE], "story style learnt from your recording")
    _tg_text("🎧 আপনার দেওয়া গল্পটা শুনে bot গল্পের ধাঁচ শিখে নিল। এখন থেকে প্রতিটা গল্প এইভাবে ধাপে ধাপে লেখা হবে:\n\n"
             + "\n".join(f"• {x}" for x in (sm.get("bn_summary") or [])[:10]))
    log("  style blueprint made from", len(allnotes), "parts")
    return True


def _file_sha1(path):
    import hashlib
    try:
        h = hashlib.sha1()
        with open(path, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest()
    except Exception:
        return ""


STYLE_PROFILE = (
    "You are ONE assistant who studied ONE recording of a Bengali audio horror story that the channel owner loves. "
    "Below are your notes on it (beats, opening, fear, talk, sound, ending). Make the blueprint of THIS recording "
    "only, so our writer can build a NEW story the same way, and say which kinds of stories it suits best.\n"
    "Nothing of its plot, names, places or sentences may be reused - only HOW it is built.\n"
    "Answer ONLY JSON: {{\"label_bn\": \"3-6 Bengali words naming this style\", "
    "\"suits\": {{\"settings\": [\"5-10 English words: village, hills, railway, city flat, hospital ...\"], "
    "\"ghosts\": [\"English words: possession, folk spirit, cursed object, unseen presence ...\"], "
    "\"genres\": [\"English words: true incident, travel, investigation, family secret, tantric ...\"], "
    "\"tellings\": [\"first person / third person / radio drama ...\"], \"intensity\": 1-5}}, "
    "\"steps\": [{{\"pct\": 10, \"do\": \"\"}}], \"craft\": [\"8-12 rules\"], \"avoid\": [\"\"], "
    "\"bn_summary\": [\"3-5 short Bengali lines for the owner\"]}}\nNOTES ({name}, about {mins} minutes):\n{notes}")


def style_profiles(sm, max_new=3):
    """V8 (your wish, 21 Nov 2026): EVERY sample recording gets its OWN assistant, who turns that recording's notes
    into its own blueprint + what kind of story it suits. New recordings added later get theirs automatically (no
    code change). Returns how many blueprints were made now."""
    if MOCK or not env("GEMINI_API_KEY"):
        return 0
    made = 0
    for name, v in sorted((sm.get("samples") or {}).items()):
        if made >= max_new:
            break
        if not isinstance(v, dict) or v.get("profile") or not v.get("notes"):
            continue
        txt = _gem_call(STYLE_PROFILE.format(name=name, mins=v.get("mins", "?"),
                                             notes=json.dumps(v["notes"], ensure_ascii=False)[:60000]),
                        json_mode=True, temp=0.3, max_tokens=6000)
        pr = extras.load_json_loose(txt or "")
        if isinstance(pr, dict) and pr.get("steps"):
            v["profile"] = pr
            v["profile_on"] = dt.date.today().isoformat()
            made += 1
            log(f"  style assistant: blueprint of {name} ready ({pr.get('label_bn', '')})")
    if made:
        _tg_text("🎧 প্রতিটা নমুনা গল্পের জন্য আলাদা সহকারী তার নিজের ধাঁচ তৈরি করল:\n" + "\n".join(
            f"• {n}: {(v.get('profile') or {}).get('label_bn', '')}" for n, v in (sm.get("samples") or {}).items()
            if isinstance(v, dict) and v.get("profile")) + "\nএখন থেকে প্রতিটা গল্পের বিষয় দেখে সবচেয়ে মানানসই ধাঁচ বেছে নেওয়া হবে।")
    return made


_STYLE_WORDS = re.compile(r"[a-z]{4,}")


def style_pick(theme="", cat="", sm=None):
    """V8: which sample recording fits THIS story best - by its subject, place, ghost, kind of story - and why.
    Returns [(name, profile, score, why)] best first (empty when no per-recording blueprint exists yet)."""
    sm = sm if isinstance(sm, dict) else _jload(STYLE_FILE, {})
    profs = [(n, v["profile"]) for n, v in (sm.get("samples") or {}).items()
             if isinstance(v, dict) and isinstance(v.get("profile"), dict) and v["profile"].get("steps")]
    if not profs:
        return []
    info = HORROR_CATS.get(cat, {}) if cat else {}
    want = set(_STYLE_WORDS.findall(f"{theme} {cat} {info.get('about', '')}".lower()))
    recent = [str(x) for x in (sm.get("picked") or [])][-6:]
    out = []
    for n, pr in profs:
        su = pr.get("suits") or {}
        bag = {}
        for k_, w_ in (("settings", 2.0), ("ghosts", 2.0), ("genres", 1.5), ("tellings", 0.5)):
            for x in su.get(k_) or []:
                for w in _STYLE_WORDS.findall(str(x).lower()):
                    bag[w] = max(bag.get(w, 0), w_)
        hits = sorted(w for w in want if w in bag or any(w[:5] == b[:5] for b in bag))
        score = sum(bag.get(w, 1.0) for w in hits) - 0.7 * recent.count(n)   # (variety: not the same one always)
        if recent and recent[-1] == n and len(profs) > 1:   # owner 29 Nov: never the same model story twice running
            score -= 50
        out.append((n, pr, round(score, 2), ", ".join(hits[:6]) or "সাধারণ মিল (বৈচিত্র্যের জন্য)"))
    out.sort(key=lambda x: (-x[2], recent.count(x[0]), x[0]))
    return out


def style_rule(theme="", cat=""):
    """the blueprint (from your recordings) for the plan, the writer and the editor.
    V8: when every recording has its own blueprint, the one that fits THIS story best leads (its steps), and the
    craft of the second-best is added when it fits almost as well; the merged blueprint stays the fallback."""
    sm = _jload(STYLE_FILE, {})
    if not isinstance(sm, dict) or env("STYLE_MODEL") == "0":
        return ""
    ranked = style_pick(theme, cat, sm) if env("STYLE_PICK") != "0" else []
    if ranked:
        n1, p1, sc1, why1 = ranked[0]
        extra = ranked[1] if len(ranked) > 1 and ranked[1][2] >= sc1 - 1.0 and ranked[1][2] > 0 else None
        STATE["style_pick"] = {"sample": n1, "why": why1, "also": extra[0] if extra else None}
        log(f"  story style: sample '{n1}' fits best ({why1})" + (f" + craft of '{extra[0]}'" if extra else ""))
        if not MOCK:
            sm["picked"] = ([str(x) for x in (sm.get("picked") or [])] + [n1])[-20:]
            _jsave(STYLE_FILE, sm)
        sm = {"steps": p1.get("steps"), "craft": (p1.get("craft") or []) + ((extra[1].get("craft") or [])[:4] if extra else []),
              "variety": sm.get("variety") or [], "avoid": (p1.get("avoid") or []) + (sm.get("avoid") or [])[:3]}
    if not sm.get("steps"):
        return ""
    steps = "\n".join(f"{k + 1}. (~{s.get('pct', '')}% of the story) {s.get('do', '')}"
                      for k, s in enumerate(sm["steps"]) if isinstance(s, dict))
    li = lambda xs: "\n".join(f"- {x}" for x in xs if x)
    return ("\nTHE OWNER'S MODEL STORIES - THE MOST IMPORTANT RULE (he gave recordings of the stories he loves and said "
            "'every story must be like this: this style, this plotting, built step by step like this'). Build THIS "
            "story with these steps, in this order, with about these shares of the length; where another rule here "
            "says otherwise about structure, these steps win. Only HOW they are built is taken - the plot, people, "
            "place, ghost and every sentence are new and your own:\n" + steps
            + ("\nHOW THEY ARE TOLD:\n" + li(sm.get("craft") or []) if sm.get("craft") else "")
            + ("\nTHEY DIFFER FROM EACH OTHER IN (vary these, never clone one):\n" + li(sm.get("variety") or [])
               if sm.get("variety") else "")
            + ("\nTHEY NEVER:\n" + li(sm.get("avoid") or []) if sm.get("avoid") else "") + "\n")


def change_requests(history):
    """v109: YOUR 'no' to a story. After the evening list you can write on Telegram '1 বদলাও' (the 2 PM story) or
    '2 বদলাও' (8 PM), and after it, if you like, what you want ('2 বদলাও, গ্রামের গল্প চাই'). That story is thrown
    away and written again (with your wish) by the next run. Returns how many requests were taken."""
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    if MOCK or DRY_RUN or not tok or not chat or env("CHANGE_REQUESTS") == "0":
        return 0
    try:
        r = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates",
                         params={"allowed_updates": json.dumps(extras.TG_UPDATES)}, timeout=30).json()
    except Exception as e:
        log("  change requests: Telegram not read -", str(e)[:100])
        return 0
    data = _jload(CHANGE_FILE, {})
    data = data if isinstance(data, dict) else {}
    seen = set(data.get("seen") or [])
    notes = data.get("notes") or {}
    plans, got = _jload(PLANS_FILE, {}), 0
    done_slots = {h.get("slot") for h in history if h.get("slot")}
    for u in r.get("result") or []:
        m = u.get("message") or {}
        uid = u.get("update_id")
        if uid in seen or str((m.get("chat") or {}).get("id")) != str(chat):
            continue
        txt = str(m.get("text") or "").strip()
        mm = re.match(r"^\s*([12১২])\s*[-:,.]?\s*(বদলাও|বদলান|বদলে দাও|বাদ|change|badlao|bodlao|bodlau|badlau)\b[\s,.:-]*(.*)$",
                      txt, re.I | re.S)
        if not mm:
            continue
        seen.add(uid)
        h = NOON if mm.group(1) in "1১" else EVENING
        wish = mm.group(3).strip()[:300]
        keys = sorted(k for k in plans if k.endswith(f"@{h}") and k not in done_slots
                      and k.split("@")[0] >= dt.datetime.now(extras.IST).date().isoformat())
        if not keys:
            _tg_text(f"🔁 {SLOT_BN[h]}-র কোনো লেখা গল্প এখন বাকি নেই - তাই বদলানোর কিছু নেই।")
            continue
        k = keys[0]
        old = _plan_title(plans[k])
        try:                                          # v115: what you did NOT like is remembered (your taste)
            tf = _jload(TASTE_FILE, {})
            tf = tf if isinstance(tf, dict) else {}
            tf.setdefault("rejected", []).append({"title": old, "about": str((plans[k].get("story") or {}).get(
                "description") or "")[:300], "wish": wish, "date": dt.datetime.now(extras.IST).date().isoformat()})
            tf["rejected"] = tf["rejected"][-30:]
            _jsave(TASTE_FILE, tf)
        except Exception:
            pass
        plans.pop(k, None)
        notes[k] = wish or "the owner did not like the story: write a completely different, better one"
        got += 1
        _tg_text(f"🔁 ঠিক আছে - '{old}' বাদ। {SLOT_BN[h]}-র জন্য নতুন গল্প লেখা হবে"
                 + (f" (আপনার কথামতো: {wish})" if wish else "") + "। নতুন নাম লেখা হলে জানিয়ে দেব।")
        log(f"  your change request: {k} will be written again" + (f" ({wish})" if wish else ""))
    data["seen"] = sorted(seen)[-300:]
    data["notes"] = notes
    if got or seen != set(data.get("seen") or []):
        _jsave(CHANGE_FILE, data)
    if got:
        _jsave(PLANS_FILE, plans)
        push_now([PLANS_FILE, CHANGE_FILE, TASTE_FILE], "your change request")
    return got


def user_wish(slot_hour):
    """the wish you sent with 'বদলাও' for the next story of this time (taken once)"""
    data = _jload(CHANGE_FILE, {})
    notes = (data.get("notes") or {}) if isinstance(data, dict) else {}
    k = next((k for k in sorted(notes) if k.endswith(f"@{slot_hour}")), None)
    if not k:
        return ""
    wish = notes.pop(k)
    data["notes"] = notes
    _jsave(CHANGE_FILE, data)
    return wish


def story_peek(plan):
    """what the story is about + how it starts and ends - for your 'yes / change' on Telegram"""
    st = plan.get("story") or {}
    desc = re.sub(r"\s+", " ", str(st.get("description") or "")).strip()[:300]
    lines = [extras.strip_tags(str(ln.get("text", ""))) for sc in (st.get("scenes") or [])[:2]
             for ln in sc.get("lines") or []][:3]
    last = [extras.strip_tags(str(ln.get("text", ""))) for ln in ((st.get("scenes") or [{}])[-1].get("lines") or [])][-1:]
    out = [desc] if desc else []
    if lines:
        out.append("শুরু: " + " / ".join(x[:120] for x in lines))
    if last:
        out.append("শেষ লাইন: " + last[0][:160])
    return "\n".join(out)


def send_title_list(day):
    """The day's titles on Telegram:  1 = 2 PM, 2 = 8 PM  (+ for each, what to paste into ChatGPT)."""
    plans = _jload(PLANS_FILE, {})
    items = [(h, plans.get(f"{day}@{h}")) for h in (NOON, EVENING)]
    items = [(h, p) for h, p in items if isinstance(p, dict) and isinstance(p.get("story"), dict)]
    if not items or env("TITLE_LIST") == "0":
        return False
    sent = _jload(TITLE_LIST, {})
    sent = sent if isinstance(sent, dict) else {}
    have = set(((sent.get(day) or {}).get("slots")) or [])
    if all(str(h) in have for h, _p in items):
        return False                                 # already sent
    d = dt.date.fromisoformat(day)
    today = dt.datetime.now(extras.IST).date()
    when = "আজকের" if d == today else ("কালকের" if (d - today).days == 1 else d.strftime("%d %b"))
    wd = BN_DAYS[d.weekday()]
    lines = [f"🎬 {when} ভিডিও ({wd}, {str(d.day).translate(BN_DIGITS)} {BN_MONTH_NAMES[d.month - 1]}):", ""]
    for h, p in items:
        lines.append(f"{SLOT_NO[h]}️⃣ {SLOT_BN[h]}: {_plan_title(p)}")
        if (p.get("state") or {}).get("trend_used"):
            lines.append("   🔥 YouTube-এ এই সপ্তাহে সবচেয়ে বেশি দেখা বিষয় নিয়ে নতুন গল্প")
    lines += ["", "নিজের thumbnail দিতে চাইলে প্রতিটা গল্পের জন্য ২টো ছবি: একটা চওড়া (16:9 - মূল ভিডিও) আর একটা লম্বা "
              "(9:16 - Reel/Short)। নিচের message-গুলোয় প্রতিটা গল্পের লেখা আর ChatGPT-র লেখা আছে।",
              "ছবি পাঠানোর সময় নিচে শুধু লিখুন 1 (দুপুরের) বা 2 (রাতের) - কোনটা চওড়া কোনটা লম্বা, bot নিজেই বুঝবে। "
              "ছবির লেখা আপনি নিজে বসাবেন - bot আপনার ছবি হুবহু দেবে, তার উপর কিছু লিখবে না।",
              "⏰ 1-এর ছবি সকাল ৮টার মধ্যে, 2-এর ছবি বিকেল ৪টের মধ্যে (রাতেই পাঠানো সবচেয়ে ভালো)। কিছু না পাঠালে "
              "bot নিজের thumbnail দেবে।"]
    ok = _tg_text("\n".join(lines))
    for h, p in items:
        try:
            # (v112: the words on the thumbnail are YOURS - the bot no longer suggests any)
            _tg_text(f"{SLOT_NO[h]}️⃣ {SLOT_BN[h]}: {_plan_title(p)}\n\n{story_peek(p)}\n\n"
                     f"গল্প পছন্দ না হলে লিখুন: {SLOT_NO[h]} বদলাও (চাইলে পরে কী চান, যেমন '{SLOT_NO[h]} বদলাও, "
                     "গ্রামের গল্প চাই')")
            _tg_text(f"{SLOT_NO[h]}️⃣ চওড়া ছবি (16:9) - ChatGPT-তে এটা paste করুন:\n\n{chatgpt_prompt(p)}")
            _tg_text(f"{SLOT_NO[h]}️⃣ লম্বা ছবি (9:16) - ChatGPT-তে এটা paste করুন:\n\n{chatgpt_prompt(p, tall=True)}")
        except Exception as e:
            log("  ChatGPT idea not sent:", str(e)[:100])
    if ok:
        sent[day] = {"slots": sorted({str(h) for h, _p in items} | have),
                     "at": dt.datetime.now(extras.IST).isoformat(timespec="minutes")}
        keep = (today - dt.timedelta(days=7)).isoformat()
        _jsave(TITLE_LIST, {k: v for k, v in sent.items() if k >= keep})
        push_now([TITLE_LIST], f"titles of {day} sent on Telegram")
        log(f"Titles of {day} sent to you on Telegram ({len(items)})")
    return ok


BN_MONTH_NAMES = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর",
                  "নভেম্বর", "ডিসেম্বর"]


# ----------------------------------------------------------------- 2) YOUR thumbnail from Telegram
def _ut_index():
    idx = _jload(UT_INDEX, {})
    idx = idx if isinstance(idx, dict) else {}
    idx.setdefault("items", [])
    idx.setdefault("seen", [])
    idx.setdefault("made", {})
    return idx


def _ut_save(idx):
    now = time.time()
    keep = []
    for it in idx["items"]:                          # pictures older than 4 days are deleted (the repo stays small)
        if now - float(it.get("sent") or 0) > 4 * 86400:
            try:
                os.remove(os.path.join(USER_THUMBS, it["file"]))
            except OSError:
                pass
        else:
            keep.append(it)
    idx["items"] = keep
    old = (dt.datetime.now(extras.IST).date() - dt.timedelta(days=7)).isoformat()
    idx["made"] = {k: v for k, v in idx["made"].items() if k >= old}
    idx["seen"] = idx["seen"][-400:]
    _jsave(UT_INDEX, idx)


def _which_slot(text):
    """'1' / '১' / 'দুপুর' = the 2 PM video, '2' / '২' / 'রাত' = the 8 PM video"""
    t = str(text or "").strip().lower()
    if not t:
        return None
    if any(w in t for w in ("দুপুর", "dupur", "noon")):
        return NOON
    if any(w in t for w in ("রাত", "raat", "night", "ratre", "rate")):
        return EVENING
    one = re.search(r"(?<![0-9০-৯])[1১](?![0-9০-৯])", t)
    two = re.search(r"(?<![0-9০-৯])[2২](?![0-9০-৯])", t)
    if one and not two:
        return NOON
    if two and not one:
        return EVENING
    return None


def _thumb_target(h, sent_at, idx):
    """which video a picture sent at `sent_at` is for: the next video of that time whose title you ALREADY had
    (a picture is never put on a story you had not seen yet). None = no such video."""
    lists = _jload(TITLE_LIST, {})
    lists = lists if isinstance(lists, dict) else {}
    for add in (0, 1):
        day = (sent_at + dt.timedelta(days=add)).date().isoformat()
        key = f"{day}@{h}"
        if _slot_time(key) <= sent_at:
            continue
        ann = (lists.get(day) or {}).get("at")
        try:
            if ann and dt.datetime.fromisoformat(ann) <= sent_at + dt.timedelta(minutes=1):
                return key
        except ValueError:
            pass
    return None


OWNER_DIR = os.path.join(HERE, "assets", "owner_voice")


def owner_voice_inbox():
    """v112: YOUR short voice messages on Telegram (2-20 seconds) are kept as the channel's own greetings - a real
    person in every video (Facebook and YouTube both check that a page is not mass-produced). 'আমার গলা মুছে দাও'
    removes them all. Returns how many new clips were taken."""
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    if MOCK or DRY_RUN or not tok or not chat or env("OWNER_VOICE") == "0":
        return 0
    try:
        r = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates",
                         params={"allowed_updates": json.dumps(extras.TG_UPDATES)}, timeout=30).json()
    except Exception as e:
        log("  your voice clips: Telegram not read -", str(e)[:100])
        return 0
    os.makedirs(OWNER_DIR, exist_ok=True)
    stp = os.path.join(OWNER_DIR, "state.json")
    st = _jload(stp, {})
    st = st if isinstance(st, dict) else {}
    seen = set(st.get("seen") or [])
    got, changed = 0, False
    for u in r.get("result") or []:
        m, uid = u.get("message") or {}, u.get("update_id")
        if uid in seen or str((m.get("chat") or {}).get("id")) != str(chat):
            continue
        txt = str(m.get("text") or "").strip()
        if re.search(r"গলা\s*মুছে\s*দাও|গলা\s*মুছুন|voice\s*delete", txt, re.I):
            seen.add(uid)
            for f in os.listdir(OWNER_DIR):
                if f.endswith((".ogg", ".mp3", ".m4a", ".wav")):
                    os.remove(os.path.join(OWNER_DIR, f))
            st["used"], st["files"] = [], {}
            changed = True
            _tg_text("🗑️ আপনার সব গলার clip মুছে দিলাম। এখন থেকে ভিডিওতে আপনার গলা থাকবে না (নতুন পাঠালে আবার থাকবে)।")
            continue
        v = m.get("voice") or m.get("audio") or {}
        if not v.get("file_id"):
            continue
        dur = int(v.get("duration") or 0)
        if not (2 <= dur <= 20):
            continue                                  # (longer voices are viewers' / your stories - not greetings)
        d0_ = int(m.get("date") or 0)
        if str(m.get("caption") or "").strip().lower().startswith(("কার্টুন", "cartoon")) or any(
                str((x.get("message") or {}).get("text") or "").strip().lower().startswith(("কার্টুন", "cartoon"))
                and len(str((x.get("message") or {}).get("text") or "")) < 30
                and 0 <= int((x.get("message") or {}).get("date") or 0) - d0_ <= 600
                and str(((x.get("message") or {}).get("chat") or {}).get("id")) == str(chat)
                for x in (r.get("result") or [])):
            continue                                  # (29 Nov 2026: 'কার্টুন' after it = the cartoon bot's greeting)
        seen.add(uid)
        changed = True
        ext = ".ogg" if m.get("voice") else os.path.splitext(str(v.get("file_name") or "a.mp3"))[1] or ".mp3"
        path = os.path.join(OWNER_DIR, f"v{uid}{ext}")
        if not _tg_file(tok, v["file_id"], path):     # (V8 fix: was the picture downloader - voices never saved)
            seen.discard(uid)
            continue
        st.setdefault("files", {})[os.path.basename(path)] = v["file_id"]   # V8: only the Telegram id is saved
        got += 1
    if changed:
        st["seen"] = sorted(seen)[-500:]
        _jsave(stp, st)
        push_now([stp], "your voice clips (ids only - the audio stays private)")
    if got:
        n_ = len(_owner_clips(st))
        _tg_text(f"✅ আপনার গলার {got}টা clip পেয়েছি (মোট {n_}টা)। প্রতিটা গল্পের শুরুতে এর একটা করে বাজবে, ঘুরিয়ে ঘুরিয়ে।")
        log(f"  your voice clips: {got} new")
    return got


def owner_intro_wav():
    """one of YOUR clips (the one used longest ago), cleaned (silence cut, even loudness) as a wav - or None"""
    if not os.path.isdir(OWNER_DIR) or env("OWNER_VOICE") == "0":
        return None
    stp = os.path.join(OWNER_DIR, "state.json")
    st = _jload(stp, {})
    st = st if isinstance(st, dict) else {}
    clips = _owner_clips(st)
    if not clips:
        return None
    used = [u for u in (st.get("used") or []) if u in clips]
    pick = next((c for c in clips if c not in used), None) or (used[0] if used else clips[0])
    used = [u for u in used if u != pick] + [pick]
    st["used"] = used
    if not os.path.exists(os.path.join(OWNER_DIR, pick)) and not _tg_file(
            env("TELEGRAM_BOT_TOKEN"), (st.get("files") or {}).get(pick, ""), os.path.join(OWNER_DIR, pick)):
        log("  your voice clip could not be fetched from Telegram this time")
        return None
    out = os.path.join(WORK, "owner_intro.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(OWNER_DIR, pick), "-af",
         "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,"
         "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,"
         "highpass=f=70,loudnorm=I=-18:TP=-2,afade=t=in:d=0.05", "-ar", str(SR), "-ac", "1", out])
    if not MOCK:
        _jsave(stp, st)
        push_now([stp], "your voice clip used")
    log(f"  your own voice opens the story ({pick})")
    return out


def _owner_clips(st):
    """V8 privacy: your clips are NOT kept in the public repo - only their Telegram ids (st['files']); the audio
    is fetched from Telegram when a video needs it. Older clips already in the folder still count."""
    have = {f for f in os.listdir(OWNER_DIR) if f.endswith((".ogg", ".mp3", ".m4a", ".wav"))} \
        if os.path.isdir(OWNER_DIR) else set()
    return sorted(have | set((st.get("files") or {}).keys()))


def _tg_file(tok, fid, path):
    """any file (voice, audio) from Telegram by its id -> path. True when saved."""
    if not (tok and fid) or MOCK:
        return False
    try:
        info = requests.get(f"https://api.telegram.org/bot{tok}/getFile", params={"file_id": fid}, timeout=30).json()
        fp = (info.get("result") or {}).get("file_path")
        if not fp:
            return False
        r = requests.get(f"https://api.telegram.org/file/bot{tok}/{fp}", timeout=300)
        if not r.ok or len(r.content) < 500:
            return False
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(r.content)
        return True
    except Exception as e:
        log("  Telegram file not downloaded:", str(e)[:120])
        return False


def _tg_download(tok, fid, path):
    from io import BytesIO
    try:
        info = requests.get(f"https://api.telegram.org/bot{tok}/getFile", params={"file_id": fid}, timeout=30).json()
        fp = (info.get("result") or {}).get("file_path")
        if not fp:
            return False
        data = requests.get(f"https://api.telegram.org/file/bot{tok}/{fp}", timeout=120).content
        img = Image.open(BytesIO(data)).convert("RGB")
        if img.width < 480 or img.height < 270:
            log(f"  your picture is too small ({img.width}x{img.height}) - not used")
            return False
        img.thumbnail((1920, 1920))
        os.makedirs(USER_THUMBS, exist_ok=True)
        img.save(path, quality=93)
        return True
    except Exception as e:
        log("  your picture could not be downloaded:", str(e)[:120])
        return False


def thumb_inbox():
    """Pictures YOU send to the bot on Telegram for a thumbnail - with '1' (2 PM video) or '2' (8 PM video) written
    under it, or as a reply to the bot's '1️⃣ / 2️⃣' message. Each is saved in the repo and confirmed on Telegram.
    Returns how many new pictures were taken."""
    tok, chat = env("TELEGRAM_BOT_TOKEN"), env("TELEGRAM_CHAT_ID")
    if MOCK or DRY_RUN or not tok or not chat or env("USER_THUMBS") == "0":
        return 0
    try:
        r = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates",
                         params={"allowed_updates": json.dumps(extras.TG_UPDATES)}, timeout=30).json()
    except Exception as e:
        log("  your Telegram pictures: could not read -", str(e)[:100])
        return 0
    idx = _ut_index()
    seen = set(idx["seen"])
    msgs = [u for u in r.get("result") or [] if isinstance(u.get("message"), dict)]
    groups = {}
    for u in msgs:                                   # several pictures sent together: the caption of one counts
        m = u["message"]
        if m.get("media_group_id") and _which_slot(m.get("caption")):
            groups[m["media_group_id"]] = _which_slot(m.get("caption"))
    plans, got, changed = _jload(PLANS_FILE, {}), 0, False
    for u in msgs:
        uid, m = u.get("update_id"), u["message"]
        if uid in seen or str((m.get("chat") or {}).get("id")) != str(chat):
            continue
        if str(m.get("caption") or "").strip().lower().startswith(("কার্টুন", "cartoon")):
            continue                                 # (29 Nov 2026: a thumbnail for the cartoon bot, not ours)
        doc = m.get("document") or {}
        if m.get("photo"):
            fid = max(m["photo"], key=lambda p: (p.get("width", 0) * p.get("height", 0), p.get("file_size", 0)))["file_id"]
        elif str(doc.get("mime_type", "")).startswith("image/"):
            fid = doc["file_id"]
        else:
            continue
        rep = m.get("reply_to_message") or {}
        h = (_which_slot(m.get("caption")) or groups.get(m.get("media_group_id"))
             or _which_slot(str(rep.get("text") or rep.get("caption") or "")[:25]))
        seen.add(uid)
        changed = True
        if h is None:
            _tg_text("🖼️ একটা ছবি পেয়েছি, কিন্তু কোন ভিডিওর জন্য বুঝতে পারিনি। ছবিটা আবার পাঠান, নিচে লিখে দিন: "
                     "1 (দুপুর ২টো) বা 2 (রাত ৮টা)।")
            continue
        sent_at = dt.datetime.fromtimestamp(int(m.get("date") or time.time()), extras.IST)
        target = _thumb_target(h, sent_at, idx)
        if not target:
            _tg_text(f"🖼️ ছবিটা পেয়েছি, কিন্তু {SLOT_BN[h]}-র পরের গল্পের নাম তখনও আপনাকে পাঠানো হয়নি - তাই এটা কোনো "
                     "ভিডিওতে বসানো হলো না। রাত ৮টার পরে নতুন নামের তালিকা পেলে তবেই ছবি পাঠাবেন।")
            continue
        if target in idx["made"]:
            p = plans.get(target) or {}
            _tg_text(f"⌛ ছবিটা দেরিতে এসেছে - {SLOT_BN[h]}-র ভিডিও ('{_plan_title(p) if p.get('story') else target}')-র thumbnail "
                     "আগেই তৈরি হয়ে গিয়েছিল, তাই এটা ব্যবহার হলো না। পরের বার একটু আগে পাঠাবেন।")
            continue
        path = os.path.join(USER_THUMBS, f"u{uid}_{h}.jpg")
        if not _tg_download(tok, fid, path):
            seen.discard(uid)                        # (tried again next time)
            continue
        try:                                         # v106: a tall picture = the phone (Reel / Short) thumbnail
            with Image.open(path) as im_:
                o_ = "p" if im_.height > im_.width * 1.15 else "l"
        except Exception:
            o_ = "l"
        idx["items"].append({"id": uid, "h": h, "sent": int(sent_at.timestamp()), "slot": target,
                             "file": os.path.basename(path), "used": None, "o": o_})
        p = plans.get(target) or {}
        d = target.split("@")[0]
        day_w = "আজ" if d == dt.datetime.now(extras.IST).date().isoformat() else "কাল"
        have_ = {it.get("o", "l") for it in idx["items"] if it.get("slot") == target and not it.get("used")}
        miss_ = ("" if {"l", "p"} <= have_ else
                 ("\n(লম্বা ছবিটা এখনো বাকি - সেটাও পাঠান, নিচে " + str(SLOT_NO[h]) + " লিখে)" if "p" not in have_ else
                  "\n(চওড়া ছবিটা এখনো বাকি - সেটাও পাঠান, নিচে " + str(SLOT_NO[h]) + " লিখে)"))
        _tg_text(f"✅ {'লম্বা (Reel/Short)' if o_ == 'p' else 'চওড়া (ভিডিও)'} ছবি পেয়েছি - {day_w} {SLOT_BN[h]}-র ভিডিও"
                 + (f" '{_plan_title(p)}'" if p.get("story") else "")
                 + f"-র {'Reel/Short-এর' if o_ == 'p' else 'মূল'} thumbnail এটাই হবে। (আরেকটা পাঠালে নতুনটাই নেওয়া হবে)" + miss_)
        log(f"  your thumbnail from Telegram for {target}")
        got += 1
    idx["seen"] = sorted(seen)
    if changed:
        _ut_save(idx)
        push_now([USER_THUMBS], "your thumbnail from Telegram")
    return got


def user_thumb_for(slot, orient=None):
    """your newest picture for this video (or None); orient 'l' = wide (16:9), 'p' = tall (9:16)"""
    idx = _ut_index()
    cands = [it for it in idx["items"] if it.get("slot") == slot and not it.get("used")
             and (orient is None or it.get("o", "l") == orient)
             and os.path.exists(os.path.join(USER_THUMBS, str(it.get("file"))))]
    if not cands:
        return None
    best = max(cands, key=lambda it: it.get("sent") or 0)
    for it in cands:
        it["used"] = slot if it is best else "a newer picture came"
    _ut_save(idx)
    return os.path.join(USER_THUMBS, best["file"])


def mark_thumb_made(slot):
    idx = _ut_index()
    idx["made"][str(slot)] = dt.datetime.now(extras.IST).isoformat(timespec="minutes")
    _ut_save(idx)


def fit_16x9(src, out, W=1280, H=720):
    """any picture -> 1280x720: nearly 16:9 is cut a little; square / tall is shown whole on a blurred copy"""
    from PIL import ImageEnhance
    img = Image.open(src).convert("RGB")
    r = img.width / img.height
    s = max(W / img.width, H / img.height)
    big = img.resize((max(W, int(img.width * s + 0.5)), max(H, int(img.height * s + 0.5))), Image.LANCZOS)
    x, y = (big.width - W) // 2, (big.height - H) // 2
    if 1.45 <= r <= 2.0:
        big.crop((x, y, x + W, y + H)).save(out, quality=95)
        return out
    bg = ImageEnhance.Brightness(big.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(28))).enhance(0.55)
    f = min(W / img.width, H / img.height)
    fg = img.resize((int(img.width * f), int(img.height * f)), Image.LANCZOS)
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    bg.save(out, quality=95)
    return out


def fit_9x16(src, out, W=1080, H=1920):
    """any picture -> 1080x1920 (the Reel / Short cover): nearly 9:16 is cut a little; others on a blurred copy"""
    from PIL import ImageEnhance
    img = Image.open(src).convert("RGB")
    r = img.width / img.height
    s = max(W / img.width, H / img.height)
    big = img.resize((max(W, int(img.width * s + 0.5)), max(H, int(img.height * s + 0.5))), Image.LANCZOS)
    x, y = (big.width - W) // 2, (big.height - H) // 2
    if 0.5 <= r <= 0.66:
        big.crop((x, y, x + W, y + H)).save(out, quality=95)
        return out
    bg = ImageEnhance.Brightness(big.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(28))).enhance(0.55)
    f = min(W / img.width, H / img.height)
    fg = img.resize((int(img.width * f), int(img.height * f)), Image.LANCZOS)
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    bg.save(out, quality=95)
    return out


def _vision(prompt, images, max_side=768):
    """Gemini (a free text model) LOOKS at pictures and answers in JSON"""
    from io import BytesIO
    key = env("GEMINI_API_KEY")
    if MOCK or not key or not images:
        return None
    parts = [{"text": prompt}]
    for k, p in enumerate(images):
        im = Image.open(p).convert("RGB")
        im.thumbnail((max_side, max_side))
        b = BytesIO()
        im.save(b, "JPEG", quality=85)
        if len(images) > 1:
            parts.append({"text": f"Picture {k + 1}:"})
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}})
    for model in extras.helper_models(key)[:4]:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": parts}],
                                    "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}},
                              timeout=120)
            if not r.ok:
                continue
            return extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e:
            log(f"  picture check ({model}): {str(e)[:100]}")
    return None


def image_has_text(path):
    """(v112: your thumbnails are ALWAYS used exactly as you sent them - you write the words yourself; the bot puts
    its words on them only with USER_THUMB_WORDS = 1)"""
    if env("USER_THUMB_WORDS") != "1":
        return True
    return _image_has_text(path)


def _image_has_text(path):
    js = _vision("Does this picture contain any written words, letters or numbers (in any language, Bengali too)? "
                 'Answer ONLY JSON: {"text": true or false}', [path])
    return bool(js.get("text")) if isinstance(js, dict) else False


def apply_user_thumb(slot, thumb, words, small, kind):
    """YOUR picture from Telegram becomes the video's thumbnail. Without words on it, the bot puts the Bengali words
    on it in the channel's style; with words, it is used as it is. The bot's own thumbnail becomes the second one
    (used only if the video gets few views)."""
    land = user_thumb_for(slot, "l") if slot else None
    tall = user_thumb_for(slot, "p") if slot else None
    src = land or tall
    if not src:
        return False
    fitted = fit_16x9(src, os.path.join(WORK, "user_thumb_16x9.jpg"))
    if os.path.exists(thumb):
        shutil.copy(thumb, os.path.join(WORK, "thumbnail_b.jpg"))
    port = os.path.join(WORK, "thumbnail_portrait.jpg")
    if tall:                                          # v106: YOUR tall picture for the Reel / Short
        try:
            if image_has_text(tall):
                fit_9x16(tall, port)
                log("YOUR tall thumbnail from Telegram (with its own words) is used for the Reel / Short")
            else:
                extras.title_poster(fit_16x9(tall, os.path.join(WORK, "user_tall_16x9.jpg")), words, port, kind,
                                    small=small, portrait=True, fallback_font=FONT)
                log("YOUR tall thumbnail from Telegram is used for the Reel / Short, with the words")
        except Exception as e:
            log("  your tall thumbnail could not be used:", str(e)[:100])
        if not land:                                  # only the tall one came: the wide one is made from it
            if image_has_text(tall):
                shutil.copy(fitted, thumb)
            else:
                extras.title_poster(fitted, words, thumb, kind, small=small, fallback_font=FONT)
            return True
    if image_has_text(src):
        shutil.copy(fitted, thumb)
        if os.path.exists(port) and not tall:
            os.remove(port)                          # (the 9:16 one is then made from your picture)
        log("YOUR thumbnail from Telegram (with its own words) is used")
    else:
        extras.title_poster(fitted, words, thumb, kind, small=small, fallback_font=FONT)
        if not tall:
            extras.title_poster(fitted, words, port, kind, small=small, portrait=True, fallback_font=FONT)
        log(f"YOUR thumbnail from Telegram is used, with the words '{words}'")
    return True


# ----------------------------------------------------------------- 3) the bot's own thumbnail: best model, early
JUDGE_PROMPT = (
    "You choose the YouTube thumbnail picture for a Bengali horror story channel. Which picture would get the most "
    "clicks on a phone screen AND has no defects? Look for: one clear, frightening focal point (a face or a "
    "figure) that reads even when small; sharp, detailed, photorealistic; dramatic cinematic lighting and strong "
    "contrast; the LEFT side darker and simpler (the title goes there); no deformed face, eyes or hands; no "
    "letters, text or watermark; not gory. Answer ONLY JSON: {\"best\": <picture number>, \"why\": \"one short "
    "sentence\"}")


def judge_pictures(paths):
    """the number (0-based) of the best thumbnail picture - Gemini looks at them; the first one if it cannot"""
    if len(paths) < 2:
        return 0
    js = _vision(JUDGE_PROMPT, paths)
    try:
        k = int(js.get("best")) - 1
        if 0 <= k < len(paths):
            log(f"  Gemini picked thumbnail picture {k + 1} of {len(paths)}: {str(js.get('why', ''))[:100]}")
            return k
    except (AttributeError, TypeError, ValueError):
        pass
    return 0


def premade_thumb(slot, out):
    """the thumbnail picture made this morning for this video (best model + Gemini's pick)"""
    p = os.path.join(THUMB_PRE, f"{str(slot).replace('@', '_')}.jpg")
    if slot and os.path.exists(p):
        shutil.copy(p, out)
        log("  thumbnail picture made this morning with the high-quality model")
        return True
    return False


def premake_thumbs(day):
    """MORNING, before anything else uses pictures: the thumbnail pictures of today's 2 PM and 8 PM videos with the
    best free model (Leonardo Lucid Origin) + 2 quick alternatives - Gemini picks the best. (Cloudflare's free
    pictures are refilled at 5:30 AM; by evening they are used up - 9 Nov the 8 PM thumbnail had to fall back.)
    A preview of each goes to you on Telegram."""
    if DRY_RUN or env("PREMAKE_THUMBS") == "0":
        return []
    plans, made = _jload(PLANS_FILE, {}), []
    os.makedirs(THUMB_PRE, exist_ok=True)
    for h in (NOON, EVENING):
        key = f"{day}@{h}"
        plan = plans.get(key)
        out = os.path.join(THUMB_PRE, f"{key.replace('@', '_')}.jpg")
        if not isinstance(plan, dict) or not isinstance(plan.get("story"), dict) or os.path.exists(out):
            continue
        story = _story_cast(plan)
        cast = Cast(story)
        t_prompt, tkind, hero, gname, _ti = thumb_plan(story, cast, plan.get("special"), plan.get("cat"))
        seed = random.randint(1, 1_000_000)
        cands = []
        if not MOCK:
            p0 = os.path.join(WORK, f"tcand_{h}_0.jpg")
            if extras.hq_image(t_prompt, p0, seed, w=int(env("HQ_W") or 1024), h=int(env("HQ_H") or 576)):
                cands.append(p0)
            for k in range(1, 1 + int(env("THUMB_ALTERNATIVES") or 2)):
                pk = os.path.join(WORK, f"tcand_{h}_{k}.jpg")
                try:
                    save_picture(cf_request(CF_MODEL, t_prompt, None, seed=seed + 101 * k), pk)
                    cands.append(pk)
                except Exception as e:
                    log(f"  thumbnail alternative {k}: {str(e)[:120]}")
                    break
        else:
            pk = os.path.join(WORK, f"tcand_{h}_0.jpg")
            Image.new("RGB", (1024, 576), (40, 10, 10)).save(pk)
            cands.append(pk)
        if not cands:
            continue
        best = cands[judge_pictures(cands)]
        from PIL import ImageEnhance
        im = Image.open(best).convert("RGB").resize((1280, 720), Image.LANCZOS)
        ImageEnhance.Sharpness(im).enhance(1.25).save(out, quality=95)
        made.append(key)
        log(f"Thumbnail picture for {SLOT_BN[h]} made this morning ({len(cands)} tried, the best kept)")
        try:                                         # a preview on Telegram, with the words it will carry
            pv = os.path.join(WORK, f"preview_{h}.jpg")
            lang = plan.get("lang") if plan.get("lang") in LANGS else "bn"
            small = _thumb_small(plan, int(plan.get("part") or 0), plan.get("special"), lang,
                                 bool(story.get("true_label")))
            extras.title_poster(out, extras.thumb_words(story, _plan_title(plan)), pv, tkind, small=small,
                                fallback_font=FONT or find_font(lang))
            tg_photo(pv, f"{SLOT_NO[h]}️⃣ {SLOT_BN[h]}: {_plan_title(plan)}\nbot-এর thumbnail এরকম হবে। নিজেরটা দিতে "
                         f"চাইলে ছবিটা পাঠান, নিচে {SLOT_NO[h]} লিখে।")
        except Exception as e:
            log("  thumbnail preview not sent:", str(e)[:120])
    if made and not MOCK:
        push_now([THUMB_PRE], "today's thumbnail pictures")
    try:                                             # older days' pictures go (the repo stays small)
        for f in os.listdir(THUMB_PRE):
            if f[:10] < (dt.date.fromisoformat(day) - dt.timedelta(days=2)).isoformat():
                os.remove(os.path.join(THUMB_PRE, f))
    except (OSError, ValueError):
        pass
    return made


def morning_prepare(day, history):
    """v68 morning: any story not yet written (the night run failed) is written now, then today's thumbnail
    pictures FIRST, then the title list (only if it did not go out last night)."""
    hist2 = list(history)
    for h in (NOON, EVENING):
        key = f"{day}@{h}"
        plan = load_plan(key)
        if not plan:
            log(f"=== Writing the story for {when_words('bn', h, 0)} ({key}) ===")
            STATE.clear()
            SCRIPTS.clear()
            try:
                plan = choose_and_write(h, hist2)
                plan = json.loads(json.dumps(plan, ensure_ascii=False, default=list))
                save_plan(key, plan)
                push_now([PLANS_FILE, MY_STORIES], f"story written for {key}")
            except Exception as e:
                log(f"  the story for {key} could not be written now ({str(e)[:200]}) - its own run will write it")
                continue
        hist2.append({"theme": plan.get("theme"), "title": plan["story"].get("title"), "lang": plan.get("lang"),
                      "category": plan.get("cat"), "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
                      "viewer_names": [p[0] for p in ((plan.get("state") or {}).get("viewer_names") or [])]})
    send_title_list(day)
    try:
        premake_thumbs(day)
    except Exception as e:
        log("  morning thumbnails skipped:", str(e)[:150])
    try:
        thumb_inbox()                                # your pictures sent during the night
    except Exception as e:
        log("  your Telegram pictures skipped:", str(e)[:120])


# ----------------------------------------------------------------- 4) the Sunday report on Telegram
LEN_FILE = os.path.join(HERE, "assets", "len_test.json")
FOLLOW_FILE = os.path.join(HERE, "assets", "followers.json")
WATCH_FILE = os.path.join(HERE, "assets", "watchdog.json")


def length_arm(day_iso, h, history=None):
    """v109 (H4): two weeks of a fair test - one day the 2 PM story is SHORT (~11 min) and the 8 PM long, the next day
    the other way round. Then the bot keeps the length that was watched more (views + how long). 'short' / 'long' /
    None (no test)."""
    if env("LEN_TEST") != "1" or os.environ.get("HORROR_MINUTES"):   # (v113: 20 minutes always; test only if LEN_TEST=1)
        return None
    d = _jload(LEN_FILE, {})
    d = d if isinstance(d, dict) else {}
    if d.get("winner"):
        return d["winner"]
    if not d.get("start"):
        d["start"] = day_iso
        if not MOCK:
            _jsave(LEN_FILE, d)
    days = (dt.date.fromisoformat(day_iso) - dt.date.fromisoformat(d["start"])).days
    if days >= int(env("LEN_TEST_DAYS") or 14) and history is not None:
        w = length_winner(history)
        if w:
            d["winner"] = w
            if not MOCK:
                _jsave(LEN_FILE, d)
                push_now([LEN_FILE], "story length test decided")
            return w
    return "short" if (days + (1 if h == EVENING else 0)) % 2 else "long"


def length_winner(history):
    """the arm whose stories were watched more (Facebook + YouTube views, and minutes watched) - or None"""
    arms = {"short": [], "long": []}
    for h in history[-80:]:
        st = h.get("stats") or {}
        if h.get("len_arm") in arms and st.get("checked"):
            mins = (float(st.get("avg_watch_ms") or 0) / 60000.0)
            arms[h["len_arm"]].append(float(st.get("fb_views") or 0) + float(st.get("views") or 0) * 1.5 + mins * 50)
    if min(len(v) for v in arms.values()) < 4:
        return None
    a = {k: sum(v) / len(v) for k, v in arms.items()}
    win = "short" if a["short"] > a["long"] * 1.1 else "long"
    _tg_text(f"📏 গল্পের দৈর্ঘ্যের পরীক্ষা শেষ: ছোট গল্প (~{env('SHORT_MINUTES') or 11} মিনিট) গড় ফল {a['short']:.0f}, "
             f"লম্বা গল্প গড় {a['long']:.0f}। এখন থেকে {'ছোট' if win == 'short' else 'লম্বা'} গল্পই হবে।")
    return win


def minutes_for(arm, default):
    return float(env("SHORT_MINUTES") or 11) if arm == "short" else default


def follower_watch(history):
    """v109 (H5): once a day the page's follower count is noted. When followers DROP, you get a Telegram note with
    what went on the page the day before - so we see which kind of post makes people leave."""
    page, token = env("FB_PAGE_ID"), env("FB_PAGE_TOKEN")
    if MOCK or DRY_RUN or not (page and token) or env("FOLLOWER_WATCH") == "0":
        return None
    today = dt.datetime.now(extras.IST).date()
    d = _jload(FOLLOW_FILE, {})
    d = d if isinstance(d, dict) else {}
    if today.isoformat() in d:
        return None
    try:
        js = requests.get(f"{extras.GRAPH}/{page}", params={"fields": "followers_count,fan_count",
                                                             "access_token": token}, timeout=30).json()
        n = int(js.get("followers_count") or js.get("fan_count") or 0)
    except Exception as e:
        log("  follower count not read:", str(e)[:100])
        return None
    if not n:
        return None
    prev = sorted(k for k in d if k < today.isoformat())
    d[today.isoformat()] = n
    keep = (today - dt.timedelta(days=60)).isoformat()
    _jsave(FOLLOW_FILE, {k: v for k, v in d.items() if k >= keep})
    push_now([FOLLOW_FILE], "followers noted")
    if prev:
        last = int(d[prev[-1]])
        diff = n - last
        log(f"  followers: {n} ({'+' if diff >= 0 else ''}{diff} since {prev[-1]})")
        if diff <= -max(3, int(last * 0.01)):
            y = (today - dt.timedelta(days=1)).isoformat()
            fl = _jload(extras.FEED_FILE, {})
            kinds = (fl.get(y) or []) if isinstance(fl, dict) else []
            names = {"main:video": "গল্পের ভিডিও", "main:reel": "Reel", "reel": "বাড়তি Reel", "photo": "ছবি-পোস্ট",
                     "question": "প্রশ্ন-পোস্ট"}
            cnt = {}
            for k_ in kinds:
                cnt[names.get(k_, k_)] = cnt.get(names.get(k_, k_), 0) + 1
            ttl = [str(h.get("title", ""))[:40] for h in history if str(h.get("date", ""))[:10] == y and h.get("title")]
            _tg_text(f"⚠️ follower কমেছে: {last} → {n} ({diff})।\nগতকাল পেজে গিয়েছিল: "
                     + (", ".join(f"{v}টা {k_}" for k_, v in cnt.items()) or "হিসেব নেই")
                     + (f"\nগল্প: {' | '.join(ttl[:3])}" if ttl else ""))
    return n


def watchdog(history):
    """v109 (X1): 16 Nov the 8 PM story never came and nobody knew. Every run looks back: a story of the last
    two days that should be out but is not -> one Telegram note (what to check)."""
    if MOCK or DRY_RUN or env("WATCHDOG") == "0":
        return []
    now = dt.datetime.now(extras.IST)
    posted = {h.get("slot") for h in history if h.get("slot") and (h.get("facebook") or h.get("youtube"))}
    data = _jload(WATCH_FILE, {})
    data = data if isinstance(data, dict) else {}
    told = set(data.get("told") or [])
    miss = []
    for back in (1, 0):
        day = (now - dt.timedelta(days=back)).date()
        for h in (NOON, EVENING):
            key = f"{day.isoformat()}@{h}"
            due = dt.datetime(day.year, day.month, day.day, h, 30, tzinfo=extras.IST)
            if now > due + dt.timedelta(minutes=30) and key not in posted and key not in told:
                miss.append(key)
    if miss:
        _tg_text("⚠️ এই গল্প(গুলো) পেজে যায়নি: " + ", ".join(
            f"{k.split('@')[0]} {SLOT_BN[int(k.split('@')[1])]}" for k in miss)
            + "\nদেখে নিন: GitHub → horror-story-bot → Actions-এ ওই সময়ের run লাল কিনা, আর cron-job.org-এ job চলেছিল কিনা।")
        told |= set(miss)
        data["told"] = sorted(told)[-40:]
        _jsave(WATCH_FILE, data)
        push_now([WATCH_FILE], "missed story noted")
    return miss


def growth_week_lines(history, week, S, avg):
    """v109 (X2): the weekly report's new lines - followers, the listener's scores, the length test, extra posts"""
    out = []
    if not MOCK:
        try:                                          # v112: how far to monetisation, and about when
            mp_ = os.path.join(HERE, "assets", "monet.json")
            meter = extras.monetization_meter(history, mp_, "(ভূতের পেজ)")
            if meter:
                out += [""] + meter + [""]
                push_now([mp_], "monetization meter")
        except Exception as e:
            log("  monetization meter skipped:", str(e)[:100])
    d = _jload(FOLLOW_FILE, {})
    if isinstance(d, dict) and len(d) >= 2:
        ks = sorted(d)
        old = next((d[k] for k in ks if k >= (dt.date.fromisoformat(ks[-1]) - dt.timedelta(days=7)).isoformat()), d[ks[0]])
        out.append(f"👥 follower: {old} → {d[ks[-1]]} ({int(d[ks[-1]]) - int(old):+d} এই সপ্তাহে)")
    sc = [float(h.get("listener_score")) for h in week if h.get("listener_score")]
    if sc:
        out.append(f"🎧 শ্রোতা-বিচারকের গড় নম্বর: {sum(sc) / len(sc):.1f}/10")
    ar = {a: avg([h for h in week if h.get("len_arm") == a]) for a in ("short", "long")}
    if all(v is not None for v in ar.values()):
        out.append(f"📏 ছোট গল্পে গড় view {ar['short']:.0f}, লম্বা গল্পে {ar['long']:.0f} (পরীক্ষা চলছে)")
    fl = _jload(extras.FEED_FILE, {})
    if isinstance(fl, dict) and fl:
        n_ = [len(v) for k, v in fl.items() if k >= (dt.datetime.now(extras.IST).date() - dt.timedelta(days=7)).isoformat()]
        if n_:
            out.append(f"📰 পেজে দিনে গড়ে {sum(n_) / len(n_):.1f}টা পোস্ট")
    return out


def weekly_report(history, force=False):
    """SUNDAY NIGHT (with the weekly compilation): the week in numbers on Telegram - views, the best stories, which
    time and which kind of story worked, your thumbnails vs the bot's, how much people watched and where they
    left, and what the bot changes next week."""
    if env("WEEKLY_REPORT") == "0":
        return False
    now = dt.datetime.now(extras.IST)
    wk = f"{now.isocalendar()[0]}-W{now.isocalendar()[1]:02d}"
    st_ = _jload(WEEKLY_FILE, {})
    st_ = st_ if isinstance(st_, dict) else {}
    if st_.get("last") == wk and not force:
        return False
    if not MOCK:
        try:
            extras.refresh_stats(history, max_items=40)
            save_history(history)
        except Exception as e:
            log("  weekly report: stats not refreshed:", str(e)[:120])
    week = []
    for h in history:
        if h.get("kind") or not (h.get("facebook") or h.get("youtube")):
            continue
        try:
            t = dt.datetime.fromisoformat(str(h.get("date")))
        except ValueError:
            continue
        if (now - t.replace(tzinfo=t.tzinfo or dt.timezone.utc)).days < 7:
            week.append(h)
    if not week:
        return False
    S = lambda h: h.get("stats") or {}
    tot = {k: sum(int(S(h).get(k) or 0) for h in week) for k in ("views", "likes", "comments")}
    d0 = now - dt.timedelta(days=6)
    lines = [f"📊 সাপ্তাহিক হিসেব ({str(d0.day).translate(BN_DIGITS)} {BN_MONTH_NAMES[d0.month - 1]} - "
             f"{str(now.day).translate(BN_DIGITS)} {BN_MONTH_NAMES[now.month - 1]})",
             f"ভিডিও: {len(week)}টা | 👁 {tot['views']} | 👍 {tot['likes']} | 💬 {tot['comments']}"]
    scored = sorted([h for h in week if S(h)], key=lambda h: extras.score(S(h)), reverse=True)
    if scored:
        lines.append("\n🏆 সেরা গল্প:")
        for k, h in enumerate(scored[:3]):
            lines.append(f"{k + 1}) {re.sub(r'[|].*$', '', str(h.get('title', '')))[:55].strip()} - 👁 {S(h).get('views', 0)}"
                         f" 👍 {S(h).get('likes', 0)} 💬 {S(h).get('comments', 0)}")

    def avg(rows, k="views"):
        v = [float(S(h).get(k) or 0) for h in rows if S(h)]
        return sum(v) / len(v) if v else None
    by_t = {w: avg([h for h in week if str(h.get("slot", "")).endswith(f"@{hh}")]) for hh, w in ((NOON, "দুপুর ২টো"),
                                                                                           (EVENING, "রাত ৮টা"))}
    by_t = {k: v for k, v in by_t.items() if v is not None}
    if len(by_t) == 2:
        lines.append("\n⏰ গড় view: " + " | ".join(f"{k}: {v:.0f}" for k, v in by_t.items()))
    try:                                             # v101: which DAY and TIME work best (last 4 weeks)
        cut_ = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=28)
        month_ = [h for h in history if not h.get("kind") and S(h) and h.get("date")
                  and dt.datetime.fromisoformat(h["date"]) >= cut_]
        BN_WD = ["সোম", "মঙ্গল", "বুধ", "বৃহস্পতি", "শুক্র", "শনি", "রবি"]
        grid_ = {}
        for h in month_:
            sl_ = str(h.get("slot") or "")
            if "@" not in sl_:
                continue
            wd_ = dt.date.fromisoformat(sl_.split("@")[0]).weekday()
            grid_.setdefault((wd_, sl_.split("@")[1]), []).append(float(S(h).get("views") or 0))
        ranked = sorted(((sum(v) / len(v), k) for k, v in grid_.items() if len(v) >= 2), reverse=True)
        if len(ranked) >= 4:
            lab_ = lambda k: f"{BN_WD[k[0]]}বার {'দুপুর ২টো' if str(k[1]) == str(NOON) else 'রাত ৮টা'}"
            lines.append(f"📅 গত ৪ সপ্তাহে সবচেয়ে ভালো: {lab_(ranked[0][1])} (গড় {ranked[0][0]:.0f}), সবচেয়ে কম: "
                         f"{lab_(ranked[-1][1])} (গড় {ranked[-1][0]:.0f})")
            if ranked[0][0] >= 2 * max(1.0, ranked[-1][0]):
                lines.append("   👉 পরামর্শ: সবচেয়ে কম চলা দিনের গল্পটা ভালো দিনে সরানো যায় - চাইলে আমাকে বলবেন")
    except Exception as e:
        log("  day/time advice skipped:", str(e)[:100])
    cats = {}
    for h in week:
        if S(h) and h.get("category") in HORROR_CATS:
            cats.setdefault(h["category"], []).append(h)
    ca = sorted(((avg(v), HORROR_CATS[c]["bn"]) for c, v in cats.items() if avg(v) is not None), reverse=True)
    if len(ca) >= 2:
        lines.append(f"🗂️ সবচেয়ে ভালো চলেছে: {ca[0][1]} (গড় {ca[0][0]:.0f}), সবচেয়ে কম: {ca[-1][1]} (গড় {ca[-1][0]:.0f})")
    ut = avg([h for h in week if h.get("thumb_src") == "user"])
    bt = avg([h for h in week if h.get("thumb_src") and h.get("thumb_src") != "user"])
    if ut is not None and bt is not None:
        lines.append(f"🖼️ thumbnail: আপনার পাঠানো ছবিতে গড় view {ut:.0f}, bot-এর ছবিতে {bt:.0f}")
    yp = [float(S(h)["yt_avg_pct"]) for h in week if S(h).get("yt_avg_pct") is not None]
    fp = [float(S(h)["watched_pct"]) for h in week if S(h).get("watched_pct") is not None]
    if yp or fp:
        lines.append("⏱️ গড়ে দেখা হয়েছে: " + " | ".join(x for x in (
            f"YouTube {sum(yp) / len(yp):.0f}%" if yp else "", f"Facebook {sum(fp) / len(fp):.0f}%" if fp else "") if x))
    leave = []
    for h in week:
        tl, d = h.get("timeline") or {}, S(h).get("yt_drop_at")
        if d is not None and tl.get("len") and tl.get("parts"):
            sec = float(tl["len"]) * float(d) / 100
            lab = next((l_ for t_, l_ in reversed(tl["parts"]) if t_ <= sec), None)
            if lab:
                leave.append(f"'{lab}' ({int(sec // 60)}:{int(sec % 60):02d})")
    if leave:
        lines.append("📉 বেশিরভাগ দর্শক যেখানে ছেড়ে গেছেন: " + ", ".join(leave[:3]))
    if not (MOCK or DRY_RUN):                         # v117: the week's most-played Reel to the page Story again
        try:
            top = extras.fb_top_reel_story(WORK)
            if top:
                lines.append(f"📲 এই সপ্তাহের সবচেয়ে বেশি চলা Reel ({top[1]} বার চালানো) আবার Facebook Story-তে দেওয়া হল")
        except Exception as e:
            log("  top Reel to Story skipped:", str(e)[:150])
    try:                                              # v109: what the new things did this week
        lines += growth_week_lines(history, week, S, avg)
    except Exception as e:
        log("  week's extra lines skipped:", str(e)[:100])
    les = (_jload(os.path.join(HERE, "assets", "lessons.json"), {}).get("horror_bn") or {})
    tips = [str(x) for x in (les.get("lessons") or [])[:3]]
    if tips:
        bn = _bn_lines(tips)
        lines.append(f"\n👉 পরের সপ্তাহের এক নম্বর কাজ (bot নিজেই করবে): {bn[0]}")     # v95
        lines.append("\n🧠 পরের সপ্তাহে bot যা মাথায় রাখবে:")
        lines += [f"• {x}" for x in bn]
    ok = _tg_text("\n".join(lines))
    if ok:
        st_["last"] = wk
        _jsave(WEEKLY_FILE, st_)
        push_now([WEEKLY_FILE, HISTORY], "weekly report sent")
        log("Weekly report sent on Telegram")
    return ok


def _bn_lines(lines):
    """the lessons in Bengali for you (one small Gemini request; English if it cannot)"""
    key = env("GEMINI_API_KEY")
    if MOCK or not key:
        return lines
    prompt = ("Translate each line into simple, natural Bengali for a non-technical reader. Answer ONLY a JSON list "
              "of strings in the same order.\n" + json.dumps(lines, ensure_ascii=False))
    for model in extras.helper_models(key)[:3]:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}},
                              timeout=90)
            if r.ok:
                out = extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
                if isinstance(out, list) and len(out) == len(lines):
                    return [str(x)[:220] for x in out]
        except Exception:
            pass
    return lines


# ----------------------------------------------------------------- 5) the stories as a YouTube podcast
def podcast_cover(name, out, lang="bn"):
    """a square cover (YouTube needs one before a playlist can be a podcast): our newest thumbnail picture, darker,
    with the playlist's name"""
    from PIL import ImageEnhance
    S_ = 1280
    src = None
    for p in sorted(glob.glob(os.path.join(THUMB_PRE, "*.jpg")) + glob.glob(os.path.join(WORK, "thumb_base.jpg")),
                    key=os.path.getmtime, reverse=True):
        src = p
        break
    if src:
        im = Image.open(src).convert("RGB")
        s = S_ / min(im.width, im.height)
        im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
        x = max(0, int(im.width * 0.62) - S_ // 2)
        im = im.crop((min(x, im.width - S_), 0, min(x, im.width - S_) + S_, S_))
        im = ImageEnhance.Brightness(im).enhance(0.6)
    else:
        im = Image.new("RGB", (S_, S_), (12, 4, 6))
    d = ImageDraw.Draw(im)
    try:
        f = extras._title_font("horror", 120, FONT or find_font(lang))[0]
    except Exception:
        f = ImageFont.load_default()
    words = str(name).split()
    rows, cur = [], ""
    for w in words:
        if cur and d.textlength(cur + " " + w, font=f) > S_ - 140:
            rows.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    rows.append(cur)
    y = S_ - 120 - 140 * len(rows)
    for r_ in rows:
        w_ = d.textlength(r_, font=f)
        d.text(((S_ - w_) / 2, y), r_, font=f, fill=(255, 235, 220), stroke_width=8, stroke_fill=(120, 0, 0))
        y += 140
    im.save(out, quality=88)
    return out


def yt_podcast(pid, name, lang="bn"):
    """YouTube: our story playlist becomes a PODCAST (listed on YouTube and YouTube Music as a show) - free and
    automatic: a square cover once, then the playlist marked as a podcast. Tried once a week until it works."""
    if MOCK or DRY_RUN or not pid or env("YT_PODCAST") == "0":
        return False
    st_ = _jload(PODCAST_FILE, {})
    st_ = st_ if isinstance(st_, dict) else {}
    s = st_.get(pid) or {}
    if s.get("ok"):
        return True
    try:
        if s.get("tried") and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(s["tried"])).days < 7:
            return False
    except ValueError:
        pass
    note = ""
    try:
        hdr = extras.yt_token()
        cover = podcast_cover(name, os.path.join(WORK, "podcast_cover.jpg"), lang)
        meta = json.dumps({"snippet": {"playlistId": pid, "type": "hero"}})
        bnd = "storybot" + str(random.randint(10 ** 8, 10 ** 9))
        body = (f"--{bnd}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n--{bnd}\r\n"
                f"Content-Type: image/jpeg\r\n\r\n").encode() + open(cover, "rb").read() + f"\r\n--{bnd}--".encode()
        r = requests.post("https://www.googleapis.com/upload/youtube/v3/playlistImages", timeout=120,
                          params={"part": "snippet", "uploadType": "multipart"},
                          headers={**hdr, "Content-Type": f"multipart/related; boundary={bnd}"}, data=body)
        if not r.ok:
            note = f"cover: {extras._yt_err(r)}"
        r = requests.put(f"{extras.YT}/playlists", params={"part": "status"}, timeout=60, headers=hdr,
                         json={"id": pid, "status": {"privacyStatus": "public", "podcastStatus": "enabled"}})
        if r.ok:
            st_[pid] = {"ok": True, "name": name, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")}
            log(f"  YouTube: the playlist '{name}' is now a PODCAST (YouTube + YouTube Music)")
            _tg_text(f"🎧 নতুন: '{name}' এখন YouTube / YouTube Music-এ পডকাস্ট হিসেবেও আছে - আলাদা কিছু করতে হবে না।")
        else:
            note = (note + " | " if note else "") + f"podcast: {extras._yt_err(r)}"
    except Exception as e:
        note = str(e)[:200]
    if note:
        log("  YouTube podcast not set yet:", note[:250])
        st_[pid] = {**s, "tried": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "why": note[:300]}
    _jsave(PODCAST_FILE, st_)
    push_now([PODCAST_FILE], "youtube podcast")
    return bool((st_.get(pid) or {}).get("ok"))



def recap_frames(history, series_id, part, lang, n=3):
    """v70 'আগের পর্বে...': real pictures from the LAST PART's film - grey, like a memory - for the opening of this
    part, while the storyteller tells what happened. (No new pictures are needed for them either.)"""
    if MOCK or DRY_RUN or env("RECAP_FRAMES") == "0" or not part or int(part) < 2 or not series_id:
        return []
    ph = next((h for h in reversed(history) if h.get("series_id") == series_id and not h.get("kind")
               and int(h.get("part") or 0) == int(part) - 1 and h.get("facebook")), None)
    if not ph:
        return []
    from PIL import ImageEnhance, ImageFilter, ImageOps
    src, length = extras.fb_video_source(ph["facebook"])
    if not src or length < 120:
        return []
    out = []
    label = "আগের পর্বে" if lang == "bn" else "पिछले भाग में"
    for k, fr in enumerate((0.36, 0.62, 0.9)[:n]):
        raw = os.path.join(WORK, f"recap_raw_{k}.jpg")
        try:
            r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{length * fr:.1f}", "-i", src,
                                "-frames:v", "1", "-q:v", "2", raw], capture_output=True, timeout=150)
            if r.returncode != 0 or not os.path.exists(raw) or os.path.getsize(raw) < 5000:
                continue
            im = Image.open(raw).convert("RGB")
            w, h = im.size
            if h > w:                                 # Facebook's 9:16 film: the picture is the band in the middle
                im = im.crop((0, int(h * 300 / 1280), w, int(h * 860 / 1280)))
            else:                                     # 16:9: without the badge at the top and the subtitles below
                im = im.crop((int(w * 0.1), int(h * 0.15), int(w * 0.9), int(h * 0.76)))
            im = ImageOps.fit(im, (W, H), Image.LANCZOS, centering=(0.5, 0.7))   # (below the heartbeat line)
            g = ImageOps.grayscale(im)                # a memory: grey with a touch of cold blue, soft, dark edges
            im = ImageOps.colorize(g, (6, 8, 14), (214, 222, 235)).filter(ImageFilter.GaussianBlur(1.1))
            im = ImageEnhance.Contrast(im).enhance(1.15)
            vg = Image.new("L", (W, H), 0)
            ImageDraw.Draw(vg).ellipse([-W * 0.18, -H * 0.3, W * 1.18, H * 1.3], fill=255)
            im = Image.composite(im, Image.new("RGB", (W, H), (0, 0, 0)), vg.filter(ImageFilter.GaussianBlur(120)))
            d = ImageDraw.Draw(im, "RGBA")
            f_ = extras._font(FONT, 34)
            txt = extras.fit_glyphs(label, FONT)
            tw = d.textlength(txt, font=f_)
            d.rounded_rectangle([40, 96, 40 + tw + 44, 96 + 56], radius=14, fill=(0, 0, 0, 170))
            d.text((62, 102), txt, font=f_, fill=(255, 215, 80, 255))
            p_ = os.path.join(WORK, f"recap_{k}.jpg")
            im.save(p_, quality=92)
            out.append(p_)
        except Exception as e:
            log("  recap picture skipped:", str(e)[:100])
        finally:
            if os.path.exists(raw):
                os.remove(raw)
    if out:
        log(f"  the recap opens with {len(out)} real pictures from part {int(part) - 1}")
    return out


# ===================================================================================================== v76: growth
ASSETS = os.path.join(HERE, "assets")
MILESTONE_FILE = os.path.join(ASSETS, "milestones.json")
COACH_FILE = os.path.join(ASSETS, "coach.json")
HOOK_FILE = os.path.join(ASSETS, "hook_test.json")         # v95: which trailer opening keeps people
KHATA_FILE = os.path.join(ASSETS, "khata.json")            # v95: the weekly mystery ledger
GROWTH_FILES = [os.path.join(ASSETS, f) for f in ("hook_test.json", "adda.json", "khata.json", "promos.json", "milestones.json", "tg_channel.json", "viewer_voice.json", "coach.json",
                                                   "messenger.json", "tg_requests.json")]


def video_len(h):
    tl = h.get("timeline") or {}
    if tl.get("len"):
        return float(tl["len"])
    if h.get("facebook"):
        try:
            return float(extras.fb_video_source(h["facebook"])[1] or 0) or None
        except Exception:
            return None
    return None


def daily_monitor(history):
    """v77: ONCE A DAY - the health of every key, the channel's numbers, the first 30 seconds, clicks, how long people
    watch: what the bot changes by itself, and (only if needed) what YOU must do. One message on Telegram."""
    coach, lines, did = extras.growth_monitor(history, COACH_FILE, "horror", "bn", video_len)
    if lines is not None and not MOCK and env("DOCTOR") != "0":
        try:                                         # owner 29 Nov: the bot learns from its own videos' numbers
            import doctor
            key_ = env("GEMINI_API_KEY")
            cn = (coach.get("counts") or {}).get(max(coach.get("counts") or {"": 0}), {})
            dl = doctor.run(history, COACH_FILE, "Bengali horror story (audio drama with pictures)", "Bengali",
                            list(HORROR_CATS), key_, extras.text_models(key_) if key_ else [],
                            counts=json.dumps(cn, ensure_ascii=False)[:300], log=log)
            if dl:
                lines += [""] + dl
        except Exception as e:
            log("  video doctor skipped:", str(e)[:120])
    if lines is not None:
        try:                                         # v95: which trailer opening wins
            hl_ = extras.hook_learn(history, HOOK_FILE)
            if hl_:
                lines.append(hl_)
        except Exception as e:
            log("  hook test skipped:", str(e)[:100])
    if lines is None or (not lines and not did and not (coach.get("last_report") or {}).get("todo")):
        return False
    todo = (coach.get("last_report") or {}).get("todo") or []
    msg = ["📈 ভূতের চ্যানেল - আজকের খবর"] + lines
    if did:
        msg += ["", "🤖 bot নিজে যা বদলাল:"] + [f"• {x}" for x in did]
    msg += ["", "⚠️ আপনাকে যা করতে হবে:"] + [f"• {x}" for x in todo] if todo else ["", "✅ সব চাবি ঠিক আছে - আপনার কিছু করার নেই।"]
    extras.telegram("\n".join(msg))
    save_history(history)
    return True


def seo_backfill(max_n=4):
    """v111: the story pages made BEFORE the search words: their words are added (a few pages per run)"""
    gdir = os.path.join(MAP_DIR, "golpo")
    lp = os.path.join(gdir, "list.json")
    lst = _jload(lp, [])
    if MOCK or DRY_RUN or not isinstance(lst, list) or env("SEO_BACKFILL") == "0":
        return 0
    n = 0
    for x in lst:
        if n >= max_n or x.get("seo"):
            continue
        f = os.path.join(gdir, f"{x.get('slug')}.html")
        if not os.path.exists(f):
            continue
        html = open(f, encoding="utf-8").read()
        if 'class="seo"' in html:
            x["seo"] = True
            continue
        body = re.sub(r"<[^>]+>", " ", (re.search(r"<article>(.*?)</article>", html, re.S) or [None, ""])[1])
        sw = story_search_words({"description": re.sub(r"\s+", " ", body)[:900]}, str(x.get("title", "")), "bn")
        if not (sw.get("bn") or sw.get("en")):
            continue
        block = extras.seo_block(sw)
        html = html.replace("</article>", "</article>" + block, 1).replace("</style>", extras.SEO_CSS + "</style>", 1)
        if sw.get("title_en"):
            html = re.sub(r"</title>", f" | {extras._esc(sw['title_en'])}</title>", html, count=1)
        kws = ", ".join(sw.get("bn", []) + sw.get("en", []))
        html = html.replace('<link rel="canonical"', f'<meta name="keywords" content="{extras._esc(kws)}"><link rel="canonical"', 1)
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(html)
        x["seo"] = True
        n += 1
    if n:
        _jsave(lp, lst)
        push_now([MAP_DIR], "search words on older story pages")
        log(f"  search words added to {n} older story page(s)")
    return n


def story_search_words(story, title, lang):
    """v111 (your idea, 18 Nov 2026): the words people really type for THIS story - its places and its ghost, in
    Bengali, in English and in Bengali written with English letters ('bagbazar ghat bhuter golpo', 'durgapur
    paranormal', 'চিত্রালয় সিনেমা দুর্গাপুর'), plus an English title and summary. They go on the story's web page (as
    readable text - Google reads what is ON the page) and into the YouTube tags and description."""
    if isinstance(story.get("_search"), dict):
        return story["_search"]
    places = ", ".join(x for x in (str(story.get("setting") or ""), str(STATE.get("district") or "")) if x)[:300]
    ans = _gem_json(
        f"A {LANGS[lang]['name']} horror story. Title: {title}. What happens: "
        f"{str(story.get('description') or story.get('summary') or '')[:700]}. Places: {places}.\n"
        "Write the words REAL people would type into Google or YouTube to find THIS story: the real town / area / "
        "street / building names in it, the ghost or belief, 'horror', 'ghost', 'paranormal', 'haunted', 'bhuter "
        "golpo'. Combine the PLACE with the horror word (e.g. 'bagbazar ghat horror', 'bagbazar bhuter golpo', "
        "'durgapur paranormal', 'চিত্রালয় সিনেমা দুর্গাপুর', 'বাগবাজার ভূতের গল্প'). Only real places of the story - never a "
        "place that is not in it. Answer ONLY JSON: {\"bn\": [8-12 Bengali search phrases], \"en\": [10-15 English "
        "phrases, some in Bengali written with English letters], \"title_en\": \"the story's title in English\", "
        "\"summary_en\": \"2-3 English sentences: what the story is about (no ending)\"}", temp=0.4)
    out = {"bn": [], "en": [], "title_en": "", "summary_en": ""}
    if isinstance(ans, dict):
        clean = lambda xs: [re.sub(r"\s+", " ", str(x)).strip()[:60] for x in (xs or []) if str(x).strip()]
        out["bn"] = list(dict.fromkeys(clean(ans.get("bn"))))[:12]
        out["en"] = list(dict.fromkeys(x.lower() for x in clean(ans.get("en"))))[:15]
        out["title_en"] = str(ans.get("title_en") or "").strip()[:110]
        out["summary_en"] = str(ans.get("summary_en") or "").strip()[:500]
    out["bn"] += [w for w in ("ভূতের গল্প", "বাংলা ভূতের গল্প") if w not in out["bn"]]
    out["en"] += [w for w in ("bhuter golpo", "bengali horror story") if w not in out["en"]]
    story["_search"] = out
    log(f"  search words: {', '.join(out['bn'][:4] + out['en'][:4])}")
    return out


def story_slug():
    s = str(SLOT or dt.datetime.now(extras.IST).strftime("%Y-%m-%d@%H"))
    return re.sub(r"[^0-9A-Za-z-]", "-", s)


def trend_theme(cat, lang, history):
    """v79: this week's most watched topic on YouTube for THIS category (searched by its own words) that we have not
    used yet - or None (then the story keeps its normal theme)"""
    if MOCK or env("TREND_STORY") == "0" or cat in ("classic",):
        return None
    try:
        tr_ = extras.trending_topics("horror", lang, os.path.join(HERE, "assets"), cat)
    except Exception as e:
        log("  trend story skipped:", str(e)[:100])
        return None
    done_ = {str(h.get("theme", "")).strip() for h in history} | {str(h.get("trend_used", "")).strip() for h in history}
    tr_ = [x.strip() for x in tr_ if x.strip() and x.strip() not in done_ and not any(x.strip() in d for d in done_ if d)]
    if not tr_:
        return None
    STATE["trend_used"] = tr_[0]
    STATE["trends"] = tr_[:6]
    log(f"TREND STORY ({cat}) - what is most watched on YouTube this week in this kind: {tr_[0][:120]}")
    return tr_[0]


def hit_for_sequel(history, lang):
    """a normal story (not a series) of the last 3-12 days that people watched at least twice as much as usual and
    that has no sequel yet - at most one sequel a week"""
    if env("SEQUELS") == "0":
        return None
    now = dt.datetime.now(dt.timezone.utc)

    def age(h):
        try:
            return (now - dt.datetime.fromisoformat(str(h.get("date")))).days
        except Exception:
            return 999
    if any(h.get("sequel_of") and age(h) < 7 for h in history[-20:]):
        return None
    recent = [h for h in history[-40:] if not h.get("kind") and h.get("stats") and h.get("lang", "bn") == lang]
    scores = sorted(extras.score(h["stats"]) for h in recent)
    if len(scores) < 6:
        return None
    med = max(scores[len(scores) // 2], 1)
    done = {h.get("sequel_of") for h in history if h.get("sequel_of")}
    for h in sorted(recent, key=lambda h: -extras.score(h["stats"])):
        if (3 <= age(h) <= 12 and not h.get("special") and not h.get("part") and not h.get("sequel_of")
                and (h.get("slot") or h.get("title")) not in done and extras.score(h["stats"]) >= 2 * med):
            log(f"SEQUEL: '{h.get('title')}' was watched {extras.score(h['stats']) / med:.1f}x more than usual")
            return h
    return None


def sequel_rule(h, lang):
    t = re.sub(r"\s*\|.*$", "", str(h.get("title", ""))).strip()
    return (f"\nSEQUEL OF OUR HIT STORY '{t}' (our listeners loved it): {h.get('summary') or h.get('theme') or ''}\n"
            "Write its second story: the same place and the same surviving people some time later, a NEW mystery that "
            "grows out of what was left unexplained; in the first minute the storyteller reminds the listener in two "
            "or three sentences what happened last time. The TITLE says that it is back (for example '"
            + t[:30] + " ফিরে এল ...'). A complete story of its own.\n")


BEST_COMMENT_FILE = os.path.join(HERE, "assets", "best_comment.json")


def add_best_comment(story, history, lang, slot_hour):
    """SUNDAY 8 PM: before the story, the storyteller reads the week's best viewer comment with the viewer's name"""
    if env("BEST_COMMENT") == "0" or slot_hour != EVENING or dt.datetime.now(extras.IST).weekday() != 6:
        return
    wk = dt.datetime.now(extras.IST).strftime("%G-W%V")
    if (_jload(BEST_COMMENT_FILE, {}) or {}).get("week") == wk:
        return
    bc = extras.best_comment(history, "horror")
    if not bc:
        return
    line = (f"গল্প শুরুর আগে... এ সপ্তাহে আপনাদের সবচেয়ে সুন্দর মন্তব্যটি লিখেছেন {bc['name']}। তিনি লিখেছেন: "
            f"“{bc['text']}”... ধন্যবাদ {bc['name']}। আর এবার, আজকের গল্প।" if lang == "bn" else
            f"कहानी से पहले... इस हफ़्ते की सबसे सुंदर टिप्पणी {bc['name']} ने लिखी: “{bc['text']}”... धन्यवाद "
            f"{bc['name']}। और अब, आज की कहानी।")
    (story.get("scenes") or [{}])[0].setdefault("lines", []).insert(0, {"speaker": "narrator", "emotion": "calm",
                                                                         "text": line})
    STATE["best_comment_id"] = bc["id"]
    _jsave(BEST_COMMENT_FILE, {"week": wk, "id": bc["id"]})
    try:
        push_now([BEST_COMMENT_FILE], "best comment of the week")
    except Exception:
        pass
    log(f"  the week's best comment (by {bc['name']}) is read before the story")


def make_web_story(story, title, video, results, base, lang, names):
    """8 vertical pictures from the finished video + 8 short lines of the story -> a Google Web Story"""
    dur_ = duration(video)
    lines = [extras.strip_tags(str(ln.get("text", ""))).strip() for sc in story.get("scenes") or []
             for ln in sc.get("lines") or [] if str(ln.get("speaker", "narrator")).lower().startswith("narrat")]
    lines = [l for l in lines if len(l) >= 20]
    if len(lines) < 8 or dur_ < 60:
        return None
    pick = [lines[int(i * (len(lines) - 1) / 7)] for i in range(8)]
    pick = [re.split(r"(?<=[।!?])\s+", p)[0][:120] for p in pick]
    urls = []
    for i in range(8):
        tsec = dur_ * (0.08 + 0.84 * i / 7)
        fr = os.path.join(WORK, f"ws_{i}.jpg")
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{tsec:.1f}", "-i", video, "-frames:v", "1", "-vf",
             "crop=ih*9/16:ih,scale=720:1280", "-q:v", "4", fr])
        urls.append(extras.gh_release_upload(fr, f"{story_slug()}_{i}.jpg", tag="webstory", ctype="image/jpeg",
                                             title="Web Story pictures"))
    if not all(urls):
        return None
    link = (f"https://youtu.be/{results['youtube']}" if results.get("youtube") else
            f"https://www.facebook.com/{results.get('facebook', '')}")
    u = extras.web_story(MAP_DIR, story_slug(), re.sub(r"\s*\|.*$", "", title).strip(), urls, pick, base, link, lang)
    log(f"  web story: {u}")
    return u


def _today_done(history, kind, days=0):
    today = dt.datetime.now(extras.IST).date()
    for h in reversed(history[-80:]):
        if h.get("kind") == kind:
            try:
                d = dt.datetime.fromisoformat(str(h["date"])).astimezone(extras.IST).date()
            except Exception:
                continue
            if (today - d).days <= days:
                return True
    return False


def _dark_bg(w, h, seed=0):
    """a dark, misty, original background when no picture can be made"""
    np = _np()
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype("float32")
    v = 1 - np.clip(np.hypot((x - w / 2) / w, (y - h * 0.45) / h) * 1.6, 0, 1)
    img = np.stack([v * 30 + 6, v * 38 + 8, v * 52 + 12], -1)
    fog = np.zeros((h // 8 + 1, w // 8 + 1), "float32")
    for _ in range(40):
        cx, cy, r = rng.uniform(0, w // 8), rng.uniform(0, h // 8), rng.uniform(4, 20)
        fog += np.exp(-(((np.arange(w // 8 + 1)[None, :] - cx) ** 2 + (np.arange(h // 8 + 1)[:, None] - cy) ** 2) / (2 * r * r)))
    fog = np.array(Image.fromarray(np.clip(fog / fog.max() * 255, 0, 255).astype("uint8")).resize((w, h))).astype("float32")
    img += fog[..., None] * np.array([0.10, 0.12, 0.16])
    return Image.fromarray(np.clip(img, 0, 255).astype("uint8"))


def _picture(prompt, w, h, path, seed=0):
    """one picture from the picture model (no people, no text) - or the misty dark background"""
    try:
        if not MOCK and not CF_QUOTA_OUT:
            save_picture(cf_request(CF_MODEL, prompt + ". Dark, atmospheric, cinematic, eerie Bengal night, no people, "
                                    "no text, no letters, no watermark", w=w, h=h, seed=seed), path)
            if os.path.exists(path) and os.path.getsize(path) > 5000:
                im = Image.open(path).convert("RGB").resize((w, h))
                im.save(path, quality=92)
                return path
    except Exception as e:
        log("  picture not made, misty background instead:", str(e)[:100])
    _dark_bg(w, h, seed).save(path, quality=92)
    return path


def _drone(secs, seed=0, heart_at=None):
    """a low, uneasy drone (and a heartbeat near the end) - our own sound, no copyright"""
    np = _np()
    rnd = np.random.default_rng(seed)
    n = int(secs * SR)
    t_ = np.arange(n) / SR
    a = 0.10 * np.sin(2 * np.pi * 55 * t_) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t_))
    a += 0.05 * np.sin(2 * np.pi * 82.4 * t_ + 0.5 * np.sin(2 * np.pi * 0.2 * t_))
    a += _filt(rnd.standard_normal(n), "lowpass", 400) * 0.06
    try:
        a += synth("wind", n, rnd) * 0.25
    except Exception:
        pass
    if heart_at is not None:
        k = int(heart_at * SR)
        hb = synth("heartbeat", n - k, rnd) * 0.6
        a[k:k + len(hb)] += hb[:n - k]
    fade = int(SR * 1.0)
    a[:fade] *= np.linspace(0, 1, fade)
    a[-fade:] *= np.linspace(1, 0, fade)
    return a / (np.abs(a).max() + 1e-9) * 0.7


def daily_text_short(history):
    """v83 - EVERY DAY: a tiny written ghost story (3-4 sentences) appearing line by line on a dark picture, with our
    own uneasy sound - a YouTube Short and a Facebook Reel at 10 AM. No voice at all."""
    global FONT
    if env("TEXT_SHORTS") == "0" or _today_done(history, "text_short"):
        return False
    lang = "bn"
    FONT = FONT or find_font(lang)
    avoid = [h.get("title") for h in history if h.get("kind") == "text_short"][-60:]
    place_day = dt.datetime.now(extras.IST).weekday() == int(env("PLACE_DAY") or 1) and env("PLACE_SHORT") != "0"
    if place_day and not MOCK:                       # v96 (H4): Tuesday - a real haunted place of Bengal (folklore)
        ms = extras.place_story(avoid, ", ".join(f"{k}={v[1]}" for k, v in DISTRICT.items()))
        if ms:
            ms["title"] = "📍 " + ms["title"]
            STATE["place_short"] = ms.get("district")
            log(f"  Tuesday: a haunted place of Bengal - {ms['title']}")
    else:
        ms = None
    topic_ = ""
    if not ms and not MOCK and env("TREND_SHORT") != "0":
        try:                                         # v101: something horror is going viral TODAY -> today's Short
            used_t = {str(h.get("trend_topic")) for h in history if h.get("trend_topic")}
            hot = extras.yt_trending("horror", lang, 6, sp="CAMSAggC")
            hot = [v for v in hot if v.get("views", 0) >= int(env("TREND_MIN_VIEWS") or 20000) and v["title"] not in used_t]
            if hot:
                topic_ = hot[0]["title"]
                ms = extras.micro_story(lang, avoid, topic=topic_)
                if ms:
                    ms["title"] = "🔥 " + ms["title"]
                    log(f"  today's trend: {topic_[:60]} ({hot[0]['views']:,} views today)")
        except Exception as e:
            log("  trend Short skipped:", str(e)[:100])
    ms = ms or (extras.micro_story(lang, avoid) if not MOCK else {
        "title": "শেষ বাসের যাত্রী", "lines": ["রাত সাড়ে এগারোটার শেষ বাসে আমি একাই ছিলাম।", "কন্ডাক্টর দুটো টিকিট কাটল।",
                                             "জিজ্ঞেস করতেই বলল, আপনার পাশের দিদিরটা।", "আমার পাশের সিট ফাঁকা ছিল।"],
        "picture": "an empty night bus interior"})
    if not ms:
        log("  text Short: no tiny story today (Gemini busy)")
        return False
    Wv, Hv = 720, 1280
    bg = _picture(ms["picture"], Wv, Hv, os.path.join(WORK, "ts_bg.jpg"), seed=len(avoid))
    lines = ms["lines"]
    per = [max(3.2, min(6.0, len(l) / 11.0)) for l in lines]
    t0, starts = 2.6, []
    for d_ in per:
        starts.append(t0)
        t0 += d_
    total = t0 + 3.0
    pngs = []

    def text_png(txt, size, color, y, path, box=True):
        im = Image.new("RGBA", (Wv, Hv), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        f = font(size)
        words, rows, cur = extras.fit_glyphs(txt, FONT).split(), [], ""
        for w_ in words:
            if cur and d.textlength(cur + " " + w_, font=f) > Wv * 0.84:
                rows.append(cur)
                cur = w_
            else:
                cur = (cur + " " + w_).strip()
        rows.append(cur)
        hh = int(size * 1.45)
        if box:
            d.rounded_rectangle([Wv * 0.05, y - 18, Wv * 0.95, y + hh * len(rows) + 10], radius=22, fill=(0, 0, 0, 120))
        for k, r_ in enumerate(rows):
            d.text(((Wv - d.textlength(r_, font=f)) / 2, y + k * hh), r_, font=f, fill=color, stroke_width=3,
                   stroke_fill=(0, 0, 0))
        im.save(path)
        return path, hh * len(rows) + 40
    title_png, _h = text_png("👻 " + ms["title"], 58, (255, 207, 74), 140, os.path.join(WORK, "ts_t.png"), box=False)
    y = 360
    for k, l in enumerate(lines):
        p_, hh = text_png(l, 40, (240, 240, 240) if k < len(lines) - 1 else (255, 90, 90), y, os.path.join(WORK, f"ts_{k}.png"))
        pngs.append(p_)
        y += hh
    end_png, _h = text_png("পুরো গল্প শুনুন আমাদের চ্যানেলে 🕯️", 36, (255, 207, 74), Hv - 220,
                           os.path.join(WORK, "ts_end.png"), box=False)
    wav = os.path.join(WORK, "ts.wav")
    write_wav(wav, _drone(total, len(avoid), heart_at=starts[-1] - 1.0))
    out = os.path.join(WORK, "text_short.mp4")
    lp = ["-loop", "1", "-framerate", "25", "-t", f"{total:.2f}"]     # (each picture as a running video)
    inputs = lp + ["-i", bg] + lp + ["-i", title_png] + sum((lp + ["-i", p_] for p_ in pngs), []) + \
        lp + ["-i", end_png] + ["-i", wav]
    fl = [f"[0:v]scale={Wv * 2}:{Hv * 2},zoompan=z='min(1+0.0009*on,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
          f"d={int(total * 25)}:s={Wv}x{Hv}:fps=25,eq=brightness=-0.12:saturation=0.85[b0]",
          "[1:v]format=rgba,fade=t=in:st=0.3:d=0.8:alpha=1[t]", "[b0][t]overlay=0:0[b1]"]
    cur = "b1"
    for k, st in enumerate(starts):
        fl.append(f"[{k + 2}:v]format=rgba,fade=t=in:st={st:.2f}:d=0.9:alpha=1[l{k}]")
        fl.append(f"[{cur}][l{k}]overlay=0:0:enable='gte(t,{st:.2f})'[c{k}]")
        cur = f"c{k}"
    ei = len(starts) + 2
    fl.append(f"[{ei}:v]format=rgba,fade=t=in:st={total - 2.8:.2f}:d=0.6:alpha=1[e]")
    fl.append(f"[{cur}][e]overlay=0:0:enable='gte(t,{total - 2.8:.2f})',format=yuv420p[v]")
    run(["ffmpeg", "-y", "-loglevel", "error"] + inputs + ["-filter_complex", ";".join(fl), "-map", "[v]",
                                                            "-map", f"{ei + 1}:a", "-t", f"{total:.2f}", "-c:v", "libx264",
                                                            "-preset", "veryfast", "-crf", "22", "-c:a", "aac", "-b:a",
                                                            "128k", out])
    log(f"Text Short ready: {ms['title']} ({total:.0f} s)")
    rec = {"date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "lang": lang, "kind": "text_short",
           "title": ms["title"]}
    if MOCK or DRY_RUN:
        return False
    tags = ["#ভূতের_গল্প", "#BhuterGolpo", "#HorrorShorts", "#ছোট_গল্প", "#shorts"]
    last_long = next((h.get("youtube") for h in reversed(_hist_safe()) if h.get("youtube") and not h.get("kind")), "")
    desc = (f"{ms['title']}\n\n" + (f"▶ আগের পুরো ভূতের গল্পটা শুনুন: https://youtu.be/{last_long}\n\n" if last_long else "")
            + " ".join(ms["lines"]) + "\n\n🕯️ রোজ পুরো ভূতের গল্প দুপুর ২টো আর রাত ৮টায়।\n\n" + " ".join(tags))
    if youtube_ready() and extras.yt_extra_ok():
        try:
            rec["youtube"] = post_to_youtube(out, None, f"{ms['title']} 👻 #Shorts", desc, ["shorts", "bhuter golpo",
                                                                                           "horror story bangla"], lang)
            log("  text Short on YouTube:", rec["youtube"])
        except Exception as e:
            log("  text Short (YouTube) skipped:", str(e)[:150])
    if env("FB_PAGE_TOKEN"):
        try:
            rec["facebook"] = extras.fb_post_reel(out, desc)
            log("  text Reel on Facebook:", rec["facebook"])
        except Exception as e:
            log("  text Reel skipped:", str(e)[:150])
    if rec.get("youtube") or rec.get("facebook"):
        if topic_:
            rec["trend_topic"] = topic_
        key_ = STATE.pop("place_short", None)
        if key_ in DISTRICT and env("GHOST_MAP") != "0":     # the place goes on the ghost map too
            try:
                items = _jload(MAP_JSON, [])
                items = items if isinstance(items, list) else []
                items.append(_pin(ms["title"].replace("📍 ", ""), key_, lang, rec.get("facebook"), rec.get("youtube"),
                                  dt.datetime.now(extras.IST).date().isoformat(), "ভূতুড়ে জায়গা"))
                _jsave(MAP_JSON, items[-3000:])
                push_now([MAP_JSON], "haunted place on the ghost map")
            except Exception as e:
                log("  haunted place pin skipped:", str(e)[:100])
        history.append(rec)
        return True
    return False


AMBIENCE_SCENES = [
    ("ভূতুড়ে বৃষ্টির রাত", "a lonely old Bengal zamindar house at night in heavy rain, one dim lantern in a window, "
                          "wet banana trees, dark sky"),
    ("শ্মশানঘাটের কুয়াশা-রাত", "a misty river ghat at night with an old temple and burning lamps far away, fog over water"),
    ("জঙ্গলের ডাকবাংলো", "an old forest dak bungalow at night in the monsoon, a hurricane lantern on the verandah, rain"),
    ("পুরনো কলকাতার গলি", "a narrow old north Kolkata lane at night in the rain, a flickering street lamp, closed doors"),
]


def weekly_ambience(history):
    """v83 - EVERY WEDNESDAY: a long 'sleep / study' video (2 hours) - a dark rainy scene with our own rain, wind,
    crickets and far-away night sounds, softly moving. No voice. YouTube + Facebook."""
    global FONT
    if (env("AMBIENCE") != "1" or dt.datetime.now(extras.IST).weekday() != int(env("AMBIENCE_DAY") or 2)
            or _today_done(history, "ambience", days=5)):
        return False
    np = _np()
    lang = "bn"
    FONT = FONT or find_font(lang)
    n_done = sum(1 for h in history if h.get("kind") == "ambience")
    name, scene = AMBIENCE_SCENES[n_done % len(AMBIENCE_SCENES)]
    hours = float(env("AMBIENCE_HOURS") or 2)
    secs = int(hours * 3600) if not MOCK else 30
    img = _picture(scene, 1280, 720, os.path.join(WORK, "amb.jpg"), seed=n_done + 77)
    # 1) 20 seconds of picture that loops without a seam: falling rain + a breathing lantern light
    base = np.asarray(Image.open(img).convert("RGB").resize((1280, 720))).astype("float32")
    rng = np.random.default_rng(n_done)
    LOOP, FPSA = 20, 25
    drops = np.c_[rng.uniform(0, 1280, 260), rng.uniform(0, 720, 260), rng.uniform(1, 3, 260)]   # x, y, speed (screens / loop)
    loop_mp4 = os.path.join(WORK, "amb_loop.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1280x720",
                           "-r", str(FPSA), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                           "-g", str(FPSA * 2), "-pix_fmt", "yuv420p", loop_mp4], stdin=subprocess.PIPE)
    import cv2
    for f in range(LOOP * FPSA):
        u = f / (LOOP * FPSA)
        fr = base * (0.86 + 0.06 * math.sin(2 * math.pi * 3 * u))
        layer = np.zeros((720, 1280), "float32")
        for x_, y_, sp in drops:
            yy = (y_ + sp * 720 * u * 4) % 720
            cv2.line(layer, (int(x_), int(yy)), (int(x_ - 3), int(yy + 18)), 1.0, 1)
        fr = fr + cv2.GaussianBlur(layer, (0, 0), 0.8)[..., None] * 70
        ff.stdin.write(np.clip(fr, 0, 255).astype("uint8").tobytes())
    ff.stdin.close()
    ff.wait()
    # 2) ten minutes of sound that loops: rain + wind + crickets + now and then a far-away night sound
    n = SR * 600 if not MOCK else SR * 30
    rnd = np.random.default_rng(n_done + 5)
    a = synth("rain", n, rnd) * 0.55 + synth("wind", n, rnd) * 0.25 + synth("crickets", n, rnd) * 0.18
    real = freesound("heavy rain on roof night", True)
    if real:
        r_ = _decode(real, 600)
        if len(r_) > SR * 20:
            a += np.resize(r_, n) * 0.6
    for k in range(int(n / SR / 75)):
        at = int(rnd.uniform(20, n / SR - 10) * SR)
        snd = synth(rnd.choice(["owl", "thunder", "creak", "drip", "clock"]), int(SR * 4), rnd) * 0.35
        a[at:at + len(snd)] += snd[:max(0, n - at)]
    xf = SR * 3                                        # the end fades into the start - the loop has no seam
    a[:xf] = a[:xf] * np.linspace(0, 1, xf) + a[-xf:] * np.linspace(1, 0, xf)
    a = a[:-xf]
    wav = os.path.join(WORK, "amb.wav")
    write_wav(wav, a / (np.abs(a).max() + 1e-9) * 0.6)
    out = os.path.join(WORK, "ambience.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", loop_mp4, "-stream_loop", "-1", "-i", wav,
         "-t", str(secs), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", out])
    hrs_bn = str(int(hours)).translate(BN_DIGITS)
    title = f"{name} 🌧️ {hrs_bn} ঘণ্টা | ঘুম আর পড়ার জন্য গা ছমছমে বৃষ্টির আবহ | Horror Rain Ambience for Sleep"[:100]
    thumb = extras.text_card(img, [name, f"{hrs_bn} ঘণ্টা ঘুমের আবহ", "কোনো কথা নেই, শুধু রাত"], os.path.join(WORK, "amb_thumb.jpg"), FONT)
    log(f"Ambience video ready: {name} ({secs / 3600:.1f} h)")
    if MOCK or DRY_RUN:
        return False
    desc = (f"{name} - {hrs_bn} ঘণ্টা একটানা বৃষ্টি, হাওয়া, ঝিঁঝিঁ আর দূরের রাতের শব্দ। ঘুমোনোর, পড়ার বা ভূতের গল্প পড়ার "
            "সময় চালিয়ে রাখুন। কোনো কথা নেই, কোনো হঠাৎ জোরে শব্দ নেই।\n\n🕯️ রোজ নতুন ভূতের গল্প দুপুর ২টো আর রাত ৮টায়।\n\n"
            "#ভূতের_গল্প #RainSounds #SleepSounds #HorrorAmbience #BhuterGolpo")
    rec = {"date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "lang": lang, "kind": "ambience",
           "title": title}
    if youtube_ready() and extras.yt_extra_ok():
        try:
            rec["youtube"] = post_to_youtube(out, thumb, title, desc, ["rain sounds", "sleep sounds", "horror ambience",
                                                                       "ভূতের গল্প", "bhuter golpo"], lang)
            log("  ambience on YouTube:", rec["youtube"])
        except Exception as e:
            log("  ambience (YouTube) skipped:", str(e)[:150])
    if env("FB_PAGE_TOKEN"):
        try:
            rec["facebook"] = post_to_facebook(out, thumb, title, desc) if REUSE_FB() else None
            log("  ambience on Facebook:", rec["facebook"])
        except Exception as e:
            log("  ambience (Facebook) skipped:", str(e)[:150])
    if rec.get("youtube") or rec.get("facebook"):
        history.append(rec)
        return True
    return False


def crossover_rule(history, part, prev):
    """ONCE A MONTH (a Bhairab case that starts in the month's last 8 days): Nilkantha Acharya and Bapi of the
    Karna Pishachini series join Bhairab Thakur and Paltu - both series' listeners meet. Both parts of the case."""
    if env("CROSSOVER") == "0":
        return ""
    if part >= 2:
        if not (prev or {}).get("crossover"):
            return ""
    else:
        now = dt.datetime.now(extras.IST) + dt.timedelta(days=1)          # (written the night before)
        last = (now.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        month = now.strftime("%Y-%m")
        if (last.day - now.day) > 7 or any(h.get("crossover") and str(h.get("date", ""))[:7] == month for h in history):
            return ""
    STATE["crossover"] = True
    log("CROSSOVER - this month's 'মহা-কেস': Bhairab Thakur and Paltu meet Nilkantha Acharya and Bapi")
    return ("\nCROSSOVER - THIS MONTH'S 'মহা-কেস': in this case our two series meet. NILKANTHA ACHARYA and his nephew BAPI "
            "(of the Karna Pishachini series; the Karna Pishachini whispers hidden truths into Nilkantha's ear, at a "
            "terrible price) come to BHAIRAB THAKUR and PALTU with a case neither can solve alone. Their looks: "
            + json.dumps(KARNA, ensure_ascii=False)[:1500] + ". Bhairab's calm tantrik method and Nilkantha's dangerous "
            "gift clash and then work together; each keeps his own way of speaking. The TITLE starts with 'মহা-কেস: '.\n")


PROMO_FILE = os.path.join(ASSETS, "promos.json")


def _clean_url(u):
    """a link without the tracking part (?si=...&utm_source=...)"""
    return str(u or "").strip().split("?")[0].split("#")[0].rstrip("/")


def _short_url(u):
    return re.sub(r"^https?://", "", _clean_url(u))


def promo_list(lang):
    """v84: our features that can be advertised RIGHT NOW (only the ones that really work - no dead links)"""
    if lang != "bn" or env("PROMOS") == "0":
        return {}
    base = map_url() if not MOCK else (env("MAP_URL") or "https://sumonsham.github.io/horror-story-bot/map/")
    bot = extras.tg_bot_link()
    ch = channel_link()
    out = {}
    if base:
        out["map"] = {"icon": "map", "head": "বাংলার ভূতের মানচিত্র", "sub": "আপনার জেলার ভূতের গল্প এক জায়গায়",
                      "sub2": "প্রতিটা নতুন গল্পের সাথে মানচিত্র নিজেই বাড়ে", "link": _short_url(base), "url": base}
    if bot and env("TG_REQUESTS") != "0":
        out["golpo_chai"] = {"icon": "bot", "head": "Telegram-এ লিখুন: গল্প চাই",
                             "sub": "সাথে সাথে একটা ছোট ভূতের গল্প আপনার কাছে", "sub2": "দিনে তিনটে পর্যন্ত, একদম বিনামূল্যে",
                             "link": _short_url(bot), "url": bot}
    if bot and env("VIEWER_VOICE") != "0":
        out["voice"] = {"icon": "voice", "head": "আপনার নিজের ভৌতিক অভিজ্ঞতা",
                        "sub": "Telegram-এ গলায় বলে পাঠান - সেটা নিয়েই গল্প হবে", "sub2": "ভয়েস মেসেজ পাঠালেই হবে",
                        "link": _short_url(bot), "url": bot}
    if ch:
        out["channel"] = {"icon": "channel", "head": "আমাদের Telegram চ্যানেল", "sub": "নতুন গল্পের খবর সবার আগে",
                          "sub2": "কোন গল্প কখন আসছে - সব এখানে", "link": _short_url(ch), "url": ch}
    if base and (MOCK or os.path.exists(os.path.join(MAP_DIR, "podcast.xml"))):
        sp = _clean_url(env("SPOTIFY_URL"))
        out["podcast"] = {"icon": "podcast", "head": "এখন Spotify-তেও শুনুন",
                          "sub": "সব ভূতের গল্প পডকাস্টে - হাঁটতে চলতে শুনুন", "sub2": "Spotify-তে আমাদের নাম লিখে খুঁজুন",
                          "link": _short_url(sp), "url": sp}
    if env("YT_LIVE") != "0":
        out["live"] = {"icon": "live", "head": "প্রতি শনিবার রাত ১০টায় লাইভ: ভূতের রাত",
                       "sub": "সপ্তাহের সেরা গল্প একটানা - YouTube-এ", "sub2": "লাইভ চ্যাটে আপনার নাম পর্দায় আসবে"}
    if base and env("STORY_PAGES") != "0":
        out["web"] = {"icon": "web", "head": "গল্পগুলো পড়তেও পারেন", "sub": "প্রতিটা গল্প লেখা আকারে আমাদের ওয়েবসাইটে",
                      "sub2": "রাতে শোনার আগে বা পরে - পড়ে নিন", "link": _short_url(base + "golpo/"), "url": base + "golpo/"}
    if env("AMBIENCE") != "0":
        out["ambience"] = {"icon": "moon", "head": "প্রতি বুধবার: ২ ঘণ্টার রাতের আওয়াজ",
                           "sub": "বৃষ্টি, হাওয়া, দূরের ঝিঁঝিঁ - ঘুম বা পড়ার জন্য", "sub2": "আমাদের YouTube চ্যানেলে"}
    out["series"] = {"icon": "star", "head": "বৃহস্পতি আর শনিবার রাত ৮টা: নতুন সিরিজ",
                     "sub": "নিশি-রেডিও, মর্গের খাতা, শেষ লোকাল, রাত-তদন্ত, ডাকবাংলোর খাতা",
                     "sub2": "প্রতি সপ্তাহে নতুন পর্ব"}
    if env("TEXT_SHORT") != "0":
        out["text_short"] = {"icon": "clock", "head": "রোজ সকাল ১০টা: এক মিনিটের ভূতের গল্প",
                             "sub": "ছোট্ট, কিন্তু রাতে মনে পড়বেই", "sub2": "YouTube Shorts আর Facebook Reels-এ"}
    return out


def promo_card_for(lang, secs):
    """(png, start, seconds) of this video's feature card - or None (every 2nd video, each feature every month)"""
    feats = promo_list(lang)
    if not feats or secs < (30 if MOCK else 120):
        return None
    pid = extras.promo_pick(PROMO_FILE, list(feats), every=int(env("PROMO_EVERY") or 2))
    if not pid:
        return None
    png = extras.promo_card_png((W, H), feats[pid], os.path.join(WORK, "promo_card.png"), FONT)
    log(f"  feature card in the video: {pid}")
    return (png, round(secs * 0.45, 1), 7.0)


def promo_monthly_post(thumb):
    """v84: one Facebook poster a day at most, every feature once a month, at least 3 days apart"""
    feats = promo_list(env("LANGUAGE") or "bn")
    if not feats or not env("FB_PAGE_TOKEN") or env("PROMO_POSTS") == "0":
        return False
    pid = extras.promo_post_due(PROMO_FILE, list(feats), gap_days=3)
    if not pid:
        return False
    f = feats[pid]
    img = extras.promo_poster(thumb, f, os.path.join(WORK, "promo_poster.jpg"), FONT)
    msg = "\n".join(x for x in [f"✨ {f['head']}", f.get("sub", ""), f.get("sub2", ""),
                                (f"👉 {f['url']}" if f.get("url") else "")] if x)
    now = dt.datetime.now(extras.IST)
    when = now.replace(hour=12, minute=15, second=0, microsecond=0)        # a quiet hour, far from the videos
    if when < now + dt.timedelta(minutes=30):
        when += dt.timedelta(days=1)
    extras.fb_schedule_photo(img, msg, when)
    extras.promo_post_done(PROMO_FILE, pid)
    log(f"  monthly feature poster scheduled on Facebook: {pid}")
    return True


def channel_link():
    """our Telegram fan channel: the one the bot found itself, else the address you gave (13 Nov 2026)"""
    return extras.tg_channel_link(ASSETS) or env("TG_CHANNEL_URL") or "https://t.me/dailyhorrorstory"


def adda_link():
    """v96: the Telegram night-adda group (13-14 Nov 2026: @dailyhorroradda)"""
    return "" if env("ADDA_LINK") == "0" else (env("ADDA_URL") or "https://t.me/dailyhorroradda")


def growth_links(lang):
    """the lines under every video: read the story, tell us your own experience by voice, our fan channel"""
    if lang != "bn":
        return ""
    out = []
    base = map_url()
    if base and env("STORY_PAGES") != "0":
        out.append(f"📖 গল্পটা পড়ুন: {base}golpo/{story_slug()}.html")
    bot = extras.tg_bot_link()
    if bot and env("VIEWER_VOICE") != "0":
        out.append(f"🎙️ আপনার নিজের ভৌতিক অভিজ্ঞতা গলায় বলে পাঠান (Telegram-এ voice message) - সেটা নিয়েই গল্প হবে: {bot}")
    ch = channel_link()
    if ch:
        out.append(f"📢 নতুন গল্পের খবর সবার আগে: {ch}")
    if base and os.path.exists(os.path.join(MAP_DIR, "khata.html")) and env("KHATA") != "0":
        out.append(f"🔎 এই সপ্তাহের রহস্য-খাতা (প্রতিটা গল্পে একটা সূত্র লুকোনো): {base}khata.html")
    if adda_link():
        out.append(f"💬 গল্প নিয়ে রাতের আড্ডা (Telegram group): {adda_link()}")
    if base and os.path.exists(os.path.join(MAP_DIR, "wiki.html")):
        out.append(f"📚 ভূতের বিশ্বকোষ - সব সিরিজ, চরিত্র আর পর্ব: {base}wiki.html")
    sp = _clean_url(env("SPOTIFY_URL"))              # v87: the Spotify page itself (the feed file is for apps only)
    if sp:
        out.append(f"🎧 Spotify-তে শুনুন: {sp}")
    ap = _clean_url(env("APPLE_PODCAST_URL") or "https://podcasts.apple.com/us/podcast/daily-horror-story/id6834719714")
    if ap and env("APPLE_PODCAST") != "0":            # v94: also on Apple Podcasts (14 Nov 2026)
        out.append(f"🍎 Apple Podcasts-এ শুনুন: {ap}")
    return "\n".join(out)


# ===================================================================================================== v95
def _gem_json(prompt, temp=0.4, strong=False):
    """one small Gemini request that answers JSON (rotates configured keys & models) - or None"""
    keys = _gem_text_keys()
    if MOCK or not keys:
        return None
    for key in keys:
        models = (gemini_models(key)[:3] + extras.helper_models(key)[:3]) if strong else extras.helper_models(key)[:4]
        for model in models:
            try:
                r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent", headers={"x-goog-api-key": key},
                                  json={"contents": [{"parts": [{"text": prompt}]}],
                                        "generationConfig": {"temperature": temp, "responseMimeType": "application/json"}},
                                  timeout=120)
                if r.ok:
                    return extras.load_json_loose(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            except Exception:
                continue
    return None


def podcast_extras(guid, base):
    """docs/podcast/<guid>.vtt (every spoken line with its time) and <guid>.chapters.json (the chapters) -
    podcast apps show them, search them and let people jump to a chapter"""
    part_times, segs = TIMELINE
    out = {}
    d_ = os.path.join(MAP_DIR, "podcast")
    os.makedirs(d_, exist_ok=True)

    def ts(x):
        x = max(0.0, float(x))
        return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{x % 60:06.3f}"
    cues = []
    for s, d, _nar, tx in segs or []:
        tx = re.sub(r"\s+", " ", extras.strip_tags(str(tx))).strip()
        if tx and d > 0.2:
            cues.append(f"{ts(s)} --> {ts(s + d)}\n{tx}")
    if len(cues) >= 5:
        with open(os.path.join(d_, f"{guid}.vtt"), "w", encoding="utf-8") as f:
            f.write("WEBVTT\n\n" + "\n\n".join(cues) + "\n")
        out["vtt"] = f"{base}podcast/{guid}.vtt"
    parts = (STATE.get("timeline") or {}).get("parts") or []
    if len(parts) >= 2:
        chap = {"version": "1.2.0", "chapters": [{"startTime": int(t_), "title": str(l_)[:80]} for t_, l_ in parts]}
        with open(os.path.join(d_, f"{guid}.chapters.json"), "w", encoding="utf-8") as f:
            json.dump(chap, f, ensure_ascii=False)
        out["chapters"] = f"{base}podcast/{guid}.chapters.json"
    return out


def folk_for_story():
    """the oldest listener's legend on the map that has not become a story yet (marked as used)"""
    items = _jload(MAP_JSON, [])
    if not isinstance(items, list):
        return None
    for x in items:
        if x.get("folk") and not x.get("used") and str(x.get("s") or "").strip():
            x["used"] = dt.datetime.now(extras.IST).date().isoformat()
            _jsave(MAP_JSON, items)
            try:
                push_now([MAP_JSON], "listener's legend becomes a story")
            except Exception:
                pass
            return x
    return None


def folk_process(max_n=5):
    """LISTENERS' GHOST MAP: a legend a viewer wrote to the bot ('লোককথা ...') is checked (a real folk legend, safe,
    no private person's name / address), retold in 2-3 lines and pinned on the ghost map with the sender's first
    name; the sender gets the link. At most 3 a day per person."""
    p = os.path.join(ASSETS, "tg_requests.json")
    d = _jload(p, {}) or {}
    q = d.get("folk") or []
    if not q or env("FOLK_MAP") == "0":
        return 0
    base = map_url()
    today = dt.datetime.now(extras.IST).date().isoformat()
    cnt = {k: v for k, v in (d.get("folk_count") or {}).items() if k.endswith(today)}
    dl = ", ".join(f"{k}={v[1]}" for k, v in DISTRICT.items())
    items = _jload(MAP_JSON, [])
    items = items if isinstance(items, list) else []
    n, keep = 0, []
    for it in q:
        if n >= max_n:
            keep.append(it)
            continue
        ck = f"{it['chat']}|{today}"
        if cnt.get(ck, 0) >= 3:
            extras.tg_send(it["chat"], "🙏 আজ আপনার ৩টে লোককথা নেওয়া হয়ে গেছে - কাল আবার পাঠাবেন।")
            continue
        ans = _gem_json("A listener sent this Bengali ghost legend from his own area for our public 'ghost map of "
                        "Bengal'. Decide: is it a folk legend / local ghost belief of a place in West Bengal, and safe to "
                        "publish (no insult, no hate, no real private person's full name, phone or address, nothing "
                        "sexual or about children being harmed)? If yes, retell it in 2-3 short Bengali (Kolkata cholit) "
                        "sentences WITHOUT any real person's name, give it a short Bengali title (max 8 words) and the "
                        "district key from this list: " + dl + ". Answer ONLY JSON: {\"ok\": true/false, \"title\": "
                        "\"..\", \"summary\": \"..\", \"district\": \"key\", \"why\": \"short reason if not ok\"}\n"
                        "Text: <<<" + it["text"][:1400] + ">>>")
        if ans is None:
            keep.append(it)                             # (Gemini busy: the next run tries again)
            break
        key_ = str((ans or {}).get("district") or "").strip().lower()
        if not (ans.get("ok") and key_ in DISTRICT and str(ans.get("summary") or "").strip()):
            extras.tg_send(it["chat"], "🙏 ধন্যবাদ! এই লেখাটা মানচিত্রে তোলা গেল না - জায়গার নাম (গ্রাম / শহর আর জেলা) আর "
                                       "সেখানকার ভূতের লোককথাটা একটু গুছিয়ে আবার পাঠাবেন। কারও আসল নাম-ঠিকানা দেবেন না।")
            continue
        pin = _pin(str(ans.get("title") or "লোককথা"), key_, "bn", None, None, today, "শ্রোতার লোককথা")
        pin.update(folk=True, s=str(ans["summary"]).strip()[:400], by=str(it.get("name") or "")[:20])
        items.append(pin)
        n += 1
        cnt[ck] = cnt.get(ck, 0) + 1
        extras.tg_send(it["chat"], f"🗺️ ধন্যবাদ {it.get('name') or 'বন্ধু'}! আপনার লোককথা \"{pin['t']}\" "
                                   f"({DISTRICT[key_][1]}) 'বাংলার ভূতের মানচিত্র'-এ উঠেছে" + (f": {base}" if base else "।"))
    d["folk"], d["folk_count"] = keep, cnt
    _jsave(p, d)
    if n:
        _jsave(MAP_JSON, items[-3000:])
        log(f"  listeners' ghost map: {n} legend(s) pinned")
        try:
            push_now([MAP_DIR, p], "listeners' legends on the ghost map")
        except Exception:
            pass
    return n


def _week_key(d_=None):
    d_ = d_ or dt.datetime.now(extras.IST).date()
    y, w, _ = d_.isocalendar()
    return f"{y}-W{w:02d}"


def khata_get(create=True):
    """THE WEEKLY MYSTERY LEDGER: one hidden case for the whole week - Monday to Friday each story carries ONE small
    clue (an ordinary-looking detail, never pointed at), the website collects them, Sunday the solution comes out."""
    k = _jload(KHATA_FILE, {}) or {}
    wk = _week_key()
    if k.get("week") == wk or not create or env("KHATA") == "0":
        return k if k.get("week") == wk else {}
    if dt.datetime.now(extras.IST).weekday() > 4:
        return {}
    ans = _gem_json("Invent ONE original Bengali ghost mystery case for a weekly puzzle page of a horror channel (it "
                    "must not copy any known story). Give: a title (Bengali, max 8 words), a 2-sentence premise in "
                    "Bengali (Kolkata cholit), EXACTLY 5 clues - each a small concrete detail (an object, a smell, a "
                    "sound, a number, a colour) written in Bengali in 3-8 words, that could naturally appear in ANY "
                    "ghost story without explaining itself - and a Bengali solution of 3-4 sentences that uses all 5 "
                    "clues. Answer ONLY JSON: {\"title\": \"..\", \"premise\": \"..\", \"clues\": [\"..\" x5], "
                    "\"solution\": \"..\"}", temp=0.9)
    if not isinstance(ans, dict) or len(ans.get("clues") or []) < 5:
        return {}
    k = {"week": wk, "title": str(ans.get("title", ""))[:80], "premise": str(ans.get("premise", ""))[:400],
         "clues": [str(c)[:80] for c in ans["clues"][:5]], "solution": str(ans.get("solution", ""))[:700],
         "used": [], "found": [], "revealed": False}
    _jsave(KHATA_FILE, k)
    log(f"  weekly mystery ledger: new case '{k['title']}'")
    return k


def khata_rule(story_holder):
    """the writer's rule for today's clue (Mon-Fri, main stories) - the clue number is kept with the story"""
    if env("KHATA") == "0" or MOCK:
        return ""
    k = khata_get()
    if not k:
        return ""
    i = len(k.get("used") or [])
    if i >= 5:
        return ""
    story_holder["khata_clue"] = i
    k.setdefault("used", []).append(i)
    _jsave(KHATA_FILE, k)
    try:
        push_now([KHATA_FILE], "weekly mystery: clue given to a story")
    except Exception:
        pass
    return (f"\nHIDDEN DETAIL (part of a weekly puzzle - very important that it stays invisible): somewhere in the "
            f"middle of the story, ONCE, let this small detail simply be there as an ordinary part of a scene: "
            f"\"{k['clues'][i]}\". Do not explain it, do not point at it, do not call it a clue, never speak to the "
            "listener about it, and it must not change the plot.\n")


def khata_record(story, title, results):
    """after a story with a clue is out: the clue + where it was hidden go on the website page"""
    i = story.get("khata_clue")
    k = _jload(KHATA_FILE, {}) or {}
    if i is None or not k.get("clues") or i >= len(k["clues"]):
        return False
    link = (f"https://youtu.be/{results['youtube']}" if results.get("youtube") else
            f"https://www.facebook.com/{results['facebook']}" if results.get("facebook") else "")
    if not any(f.get("i") == i for f in k.get("found") or []):
        k.setdefault("found", []).append({"i": i, "clue": k["clues"][i], "title": re.sub(r"\s*\|.*$", "", title)[:80],
                                          "link": link})
    _jsave(KHATA_FILE, k)
    return khata_page(k)


def khata_page(k):
    """docs/khata.html - the case, the clues found so far (with the story each was hidden in), Sunday the solution"""
    if not k.get("title"):
        return False
    e = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rows = "".join(f"<li><b>সূত্র {f['i'] + 1}:</b> {e(f['clue'])}<br><small>লুকিয়ে ছিল: "
                   + (f"<a href='{e(f['link'])}'>{e(f['title'])}</a>" if f.get("link") else e(f["title"])) + "</small></li>"
                   for f in sorted(k.get("found") or [], key=lambda f: f["i"]))
    sol = (f"<h2>🔓 সমাধান</h2><p>{e(k['solution'])}</p>" if k.get("revealed") else
           "<p class='w'>সপ্তাহ জুড়ে প্রতিটা গল্পে একটা করে সূত্র লুকোনো থাকে। রবিবার সমাধান এখানে খুলবে।</p>")
    html = (f"<!doctype html><html lang='bn'><head><meta charset='utf-8'><meta name='viewport' "
            "content='width=device-width,initial-scale=1'><title>রহস্য-খাতা</title><style>body{margin:0;background:#0b0b10;"
            "color:#f2efe9;font-family:'Noto Sans Bengali',system-ui,sans-serif}main{max-width:760px;margin:0 auto;"
            "padding:18px 16px 40px}h1{color:#ffcf4a}a{color:#ffd9d9}li{background:#16161f;margin:10px 0;padding:12px;"
            "border-radius:10px;list-style:none;border-left:4px solid #e23b3b}.w{color:#a9a3b5}</style></head><body><main>"
            f"<h1>🔎 এই সপ্তাহের রহস্য-খাতা</h1><h2>{e(k['title'])}</h2><p>{e(k['premise'])}</p>"
            f"<h3>পাওয়া সূত্র ({len(k.get('found') or [])} / 5)</h3><ul>{rows or '<li>প্রথম সূত্র আসছে সোমবারের গল্পে</li>'}</ul>"
            f"{sol}<p><a href='./'>← ভূতের মানচিত্র</a></p></main></body></html>")
    os.makedirs(MAP_DIR, exist_ok=True)
    with open(os.path.join(MAP_DIR, "khata.html"), "w", encoding="utf-8") as f:
        f.write(html)
    return True


def khata_sunday():
    """Sunday: the solution on the page and in the fan channel (once)"""
    if env("KHATA") == "0" or dt.datetime.now(extras.IST).weekday() != 6:
        return False
    k = _jload(KHATA_FILE, {}) or {}
    if k.get("week") != _week_key() or k.get("revealed") or not k.get("found"):
        return False
    k["revealed"] = True
    _jsave(KHATA_FILE, k)
    khata_page(k)
    base = map_url()
    extras.tg_channel_post(ASSETS, f"🔓 এই সপ্তাহের রহস্য-খাতার সমাধান: {k['title']}\n\n{k['solution']}"
                           + (f"\n\nসব সূত্র আর কোন গল্পে লুকিয়ে ছিল: {base}khata.html" if base else ""))
    push_now([MAP_DIR, KHATA_FILE], "weekly mystery solved")
    log("  weekly mystery ledger: solution revealed")
    return True


def growth_start(history):
    """every run: answers under YouTube comments, the fan channel's waiting messages, viewers' voice stories,
    and (once a day) the subscriber / follower milestones"""
    lang = env("LANGUAGE") or "bn"
    try:
        if extras.yt_reply_fans(history, lang, "horror"):
            save_history(history)
    except Exception as e:
        log("  YouTube replies skipped:", str(e)[:120])
    try:
        extras.tg_channel_flush(ASSETS)
    except Exception as e:
        log("  fan channel skipped:", str(e)[:100])
    try:
        extras.viewer_voice_process(ASSETS)
    except Exception as e:
        log("  viewer voices skipped:", str(e)[:100])
    try:                                             # v82: people who wrote to the Page on Messenger
        last_ = [h for h in history if not h.get("kind") and (h.get("youtube") or h.get("facebook"))][-2:]
        links_ = [f"{re.sub(r'[|].*$', '', str(h.get('title', ''))).strip()}: " +
                  (f"https://youtu.be/{h['youtube']}" if h.get("youtube") else f"https://www.facebook.com/{h['facebook']}")
                  for h in reversed(last_)]
        extras.messenger_replies("horror", links_, extras.tg_bot_link())
    except Exception as e:
        log("  Messenger skipped:", str(e)[:100])
    try:                                             # v83: 'গল্প চাই' on Telegram
        last1 = next((h for h in reversed(history) if not h.get("kind") and h.get("youtube")), None)
        extras.tg_requests_answer(ASSETS, f"https://youtu.be/{last1['youtube']}" if last1 else "")
    except Exception as e:
        log("  Telegram story requests skipped:", str(e)[:100])
    for fn_, nm_ in ((lambda: request_mining(history), "viewers' requests"),
                     (folk_process, "listeners' ghost map"), (khata_sunday, "weekly mystery"),
                     (lambda: extras.adda_summary(ASSETS, env("GEMINI_API_KEY")), "night adda")):
        try:                                         # v95
            fn_()
        except Exception as e:
            log(f"  {nm_} skipped:", str(e)[:120])
    try:
        got = extras.milestone_check(MILESTONE_FILE)
        if got:
            celebrate_milestone(got, lang)
    except Exception as e:
        log("  milestones skipped:", str(e)[:100])
    if env("MONITOR") != "0":
        try:
            daily_monitor(history)
        except Exception as e:
            log("  daily monitor skipped:", str(e)[:150])
    try:
        push_now([f for f in GROWTH_FILES if os.path.exists(f)], "growth notes")
    except Exception:
        pass


def celebrate_milestone(got, lang):
    global FONT
    FONT = FONT or find_font(lang)
    pf = {"yt": "YouTube", "fb": "Facebook"}[got["platform"]]
    log(f"MILESTONE: {got['n']:,} on {pf} ({got['count']:,} now) - a thank-you")
    bg = next((os.path.join(THUMB_B, f) for f in sorted(os.listdir(THUMB_B)) if f.endswith(".jpg")), None) \
        if os.path.isdir(THUMB_B) else None
    card = extras.milestone_card(bg, got["n"], got["platform"], lang, os.path.join(WORK, "milestone.jpg"), FONT)
    num = str(got['n']).translate(extras.BN_DIG)
    word = "সাবস্ক্রাইবার" if got["platform"] == "yt" else "ফলোয়ার"
    text = (f"🕯️ আজ আমরা {num} জন {word}-এর পরিবার! প্রতিটা রাতে আমাদের গল্প শোনার জন্য আপনাদের সবাইকে অন্তর থেকে "
            "ধন্যবাদ। আরও গভীর, আরও অন্ধকার গল্প আসছে...")
    try:
        if env("FB_PAGE_TOKEN"):
            extras.fb_photo(card, text)
    except Exception as e:
        log("  milestone photo skipped:", str(e)[:100])
    extras.tg_channel_post(ASSETS, text, card)
    extras.telegram(f"🎉 মাইলফলক: {pf}-এ {num} জন {word} পার হলো ({got['count']:,})! পরের গল্পে গল্পকার সবাইকে "
                    "ধন্যবাদ জানাবেন।")


def milestone_rule():
    got = extras.milestone_take(MILESTONE_FILE)
    if not got:
        return ""
    STATE["milestone"] = got
    word = "subscribers on YouTube" if got["platform"] == "yt" else "followers on Facebook"
    return (f"\nMILESTONE THANKS: our channel has just passed {got['n']} {word}. The narrator's VERY FIRST line (before "
            "the story begins) warmly thanks this family of listeners in one or two sentences - grateful and grave, "
            "never asking for likes, shares or subscriptions - then the story starts.\n")


def growth_after_post(story, title, results, history, lang, video, thumb, slot_hour, special, viewer):
    """after a story is posted: the Facebook countdown story, the fan channel, the story as Facebook text (2 PM),
    the story's own web page, the podcast episode, an old video's best moment as a Short (Tue / Thu night)"""
    log(f"After-post steps: map={'yes' if map_url() else 'NO'}, token={'yes' if env('GITHUB_TOKEN') else 'NO'}")
    at = extras.publish_time()
    when_bn = SLOT_BN.get(slot_hour, "") if isinstance(SLOT_BN, dict) else ""
    fb_link = f"https://www.facebook.com/{results['facebook']}" if results.get("facebook") else ""
    yt_link = f"https://youtu.be/{results['youtube']}" if results.get("youtube") else ""
    clean = re.sub(r"\s*[|].*$", "", title).strip()
    changed = []
    # v84: once in a while (each feature once a month) a Facebook poster for one of our features
    try:
        if results.get("facebook") and promo_monthly_post(thumb):
            changed.append(PROMO_FILE)
    except Exception as e:
        log("  feature poster skipped:", str(e)[:150])
    # 10) Facebook photo story: countdown
    if at and results.get("facebook") and env("FB_COUNTDOWN") != "0":
        try:
            card = extras.story_card_vertical(thumb, [f"আজ {when_bn}", clean[:40], "👻 নতুন ভূতের গল্প"],
                                              os.path.join(WORK, "countdown.jpg"), FONT)
            extras.fb_photo_story(card)
            log("  Facebook story: countdown picture posted")
        except Exception as e:
            log("  Facebook countdown story skipped:", str(e)[:150])
    # 6) fan channel: now 'coming', at the time 'here it is'
    try:
        if extras.tg_get(ASSETS).get("id"):
            extras.tg_channel_post(ASSETS, f"🕯️ আজ {when_bn}: {clean}\n\nতৈরি থাকুন...", thumb)
            extras.tg_channel_post(ASSETS, f"👻 এসে গেছে: {clean}\n\n▶ YouTube: {yt_link}\n▶ Facebook: {fb_link}".strip(),
                                   at=at or dt.datetime.now(dt.timezone.utc))
            changed.append(os.path.join(ASSETS, "tg_channel.json"))
    except Exception as e:
        log("  fan channel post skipped:", str(e)[:100])
    names = {str(c.get("name", "")).lower(): str(c.get("name_local") or c.get("name")) for c in story.get("characters") or []}
    # 7) the story as Facebook text (the 2 PM story, 3 hours after the video)
    if slot_hour == NOON and fb_link and env("FB_TEXT_STORY") != "0" and lang == "bn":
        try:
            part_text = extras.story_text(story, names, frac=0.45, max_chars=6000)
            msg = (f"📖 {clean}\n\n{part_text}\n\n... তারপর কী হলো? বাকি গল্পটা শুনুন: {fb_link}")
            extras.fb_schedule_photo(thumb, msg, (at or dt.datetime.now(dt.timezone.utc)) + dt.timedelta(hours=3))
            log("  the story as text: scheduled on Facebook 3 hours after the video")
        except Exception as e:
            log("  written story post skipped:", str(e)[:150])
    # 4) a safe copy of the video (GitHub release) - also used by the live and the old-video Shorts
    try:
        bk = extras.backup_video(video, f"{story_slug()}.mp4")
        if bk and history and history[-1].get("title") == title:
            history[-1]["backup"] = bk
            save_history(history)
            log("  video backup kept")
    except Exception as e:
        log("  video backup skipped:", str(e)[:150])
    if results.get("youtube"):
        try:
            extras.VIDEO_SECS[results["youtube"]] = duration(video)
        except Exception:
            pass
    # 3) the story's own web page (+ list + sitemap)
    base = map_url()
    if base and env("STORY_PAGES") != "0":
        try:
            when_d = (at or dt.datetime.now(dt.timezone.utc)).astimezone(extras.IST).date().isoformat()
            extras.story_page(MAP_DIR, story_slug(), title, extras.story_text(story, names), results.get("youtube"),
                              results.get("facebook"), base, lang, when_d, seo=story_search_words(story, title, lang))
            changed.append(MAP_DIR)
            log(f"  story web page: {base}golpo/{story_slug()}.html")
        except Exception as e:
            log("  story web page skipped:", str(e)[:150])
    # 2) a Google Web Story (tap-through pictures, shown in Google Discover)
    if base and env("WEB_STORY") != "0" and env("GITHUB_TOKEN"):
        try:
            make_web_story(story, title, video, results, base, lang, names)
            changed.append(MAP_DIR)
        except Exception as e:
            log("  web story skipped:", str(e)[:150])
    try:                                             # v101: the encyclopedia page
        if base and wiki_page(history):
            changed.append(MAP_DIR)
    except Exception as e:
        log("  wiki page skipped:", str(e)[:100])
    # v95: the weekly mystery's clue of this story on the website; the night adda question (8 PM story)
    try:
        if story.get("khata_clue") is not None and khata_record(story, title, results):
            changed += [MAP_DIR, KHATA_FILE]
    except Exception as e:
        log("  weekly mystery page skipped:", str(e)[:100])
    if slot_hour == EVENING and STATE.get("adda_q"):
        try:
            if extras.adda_ask(ASSETS, re.sub(r"\s*\|.*$", "", title).strip(), STATE["adda_q"], yt_link or fb_link):
                log("  night adda: question posted in the Telegram group")
                changed.append(os.path.join(ASSETS, "adda.json"))
        except Exception as e:
            log("  night adda skipped:", str(e)[:100])
    # 4) podcast episode (Spotify / Apple read the feed by themselves)
    if not (base and env("GITHUB_TOKEN")):
        log("  story page / podcast skipped: " + ("the ghost-map address is not live" if not base else
                                                  "GITHUB_TOKEN is missing in horror-story.yml"))
    if base and env("PODCAST_FEED") != "0" and env("GITHUB_TOKEN") and dest_on("podcast"):
        try:
            mp3 = os.path.join(WORK, f"{story_slug()}.mp3")
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-vn", "-ac", "1", "-ar", "44100",
                 "-af", env("PODCAST_LOUDNORM") or "loudnorm=I=-16:TP=-1.5:LRA=11",   # V8: podcast loudness (-16 LUFS)
                 "-b:a", "64k", mp3])
            url = extras.gh_release_upload(mp3, os.path.basename(mp3))
            if url:
                pub = (at or dt.datetime.now(dt.timezone.utc))
                ep_ = {"guid": story_slug(), "title": title, "url": url, "bytes": os.path.getsize(mp3),
                       "secs": duration(video), "date": pub.strftime("%a, %d %b %Y %H:%M:%S +0000"),
                       "desc": podcast_notes(story, lang)}
                try:                                 # v101: the episode's own square picture (its thumbnail)
                    pdir_ = os.path.join(MAP_DIR, "podcast")
                    os.makedirs(pdir_, exist_ok=True)
                    im_ = Image.open(thumb).convert("RGB")
                    s_ = min(im_.size)
                    im_ = im_.crop(((im_.width - s_) // 2, (im_.height - s_) // 2, (im_.width + s_) // 2,
                                    (im_.height + s_) // 2)).resize((1400, 1400), Image.LANCZOS)
                    pimg_ = os.path.join(pdir_, f"{story_slug()}.jpg")
                    for q_ in (85, 75, 65):
                        im_.save(pimg_, quality=q_, optimize=True)
                        if os.path.getsize(pimg_) <= 500_000:
                            break
                    ep_["image"] = f"{base}podcast/{story_slug()}.jpg"
                except Exception as e:
                    log("  episode picture skipped:", str(e)[:100])
                try:                                 # v96 (H3): the words and the chapters, for Spotify / Apple
                    ep_.update(podcast_extras(story_slug(), base))
                except Exception as e:
                    log("  podcast transcript / chapters skipped:", str(e)[:100])
                extras.podcast_feed(MAP_DIR, base, ep_,
                    env("PODCAST_TITLE") or "Daily Horror Story", thumb, lang)   # v88: the show's name in English
                changed.append(MAP_DIR)
                log("  podcast episode added to the feed")
        except Exception as e:
            log("  podcast episode skipped:", str(e)[:150])
    # 11) the viewer whose voice became this story hears it first
    if viewer and str(viewer.get("id", "")).startswith("tg_"):
        try:
            extras.viewer_voice_done(ASSETS, viewer["id"], [x for x in (yt_link, fb_link) if x])
        except Exception:
            pass
    # 8) an old video's scariest moment as a new Short / Reel (Tuesday and Thursday nights)
    if (slot_hour == EVENING and dt.datetime.now(extras.IST).weekday() in (1, 3) and env("OLD_SHORTS") != "0"):
        try:
            if old_video_short(history, lang):
                save_history(history)
        except Exception as e:
            log("  old-video short skipped:", str(e)[:150])
    if changed:
        try:
            push_now(sorted(set(changed)), "story page, podcast, fan channel")
        except Exception:
            pass


PUBLISH_STATE = os.path.join(HERE, "assets", "publish_state.json")


def publish_state_save(slot, rec, yt_title, yt_desc, yt_tags, fb_desc, lang):
    """V8: one record per story slot - every destination separately (id, or why it failed), plus what is needed
    to post it again later to ONLY the missing place (/retry_publish). No secret is stored."""
    ps = _jload(PUBLISH_STATE, {})
    ps = ps if isinstance(ps, dict) else {}
    key = str(slot or rec.get("date", "")[:16])
    ps[key] = {"date": rec.get("date"), "title": rec.get("title"), "lang": lang,
               "yt_title": str(yt_title or "")[:100], "yt_description": str(yt_desc or "")[:4900],
               "yt_tags": list(yt_tags or [])[:30], "fb_description": str(fb_desc or "")[:4900],
               "destinations": {
                   "youtube": {"id": rec.get("youtube"), "on": dest_on("youtube")},
                   "facebook": {"id": rec.get("facebook"), "on": dest_on("facebook")},
                   "fb_reel": {"id": rec.get("fb_reel")}, "yt_short": {"id": rec.get("yt_short")},
                   "podcast": {"guid": story_slug() if dest_on("podcast") else None, "on": dest_on("podcast")}},
               "backup": rec.get("backup"), "story_class": rec.get("story_class")}
    for k in sorted(ps)[:-40]:
        ps.pop(k, None)
    _jsave(PUBLISH_STATE, ps)
    push_now([PUBLISH_STATE], "publish state")


def retry_publish(history):
    """V8 /retry_publish: the newest story (last 30 hours) goes again ONLY where it is missing (YouTube /
    Facebook), from the safe copy in the 'videos' release. Never twice: the platform itself is checked first
    (repair_lost_posts) and a destination that has an id is never posted again."""
    ps = _jload(PUBLISH_STATE, {})
    recs = [h for h in history[-6:] if h.get("slot") and h.get("backup")]
    if not recs:
        _tg_text("🔁 আবার-চেষ্টা: সাম্প্রতিক কোনো ভিডিওর নিরাপদ কপি পাওয়া গেল না - কিছু করা হল না।")
        return
    rec = recs[-1]
    try:
        age_h = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(rec["date"])).total_seconds() / 3600
    except Exception:
        age_h = 0
    st = (ps or {}).get(str(rec.get("slot"))) or {}
    missing = [d for d in ("youtube", "facebook") if not rec.get(d) and dest_on(d)]
    if age_h > 30 or not missing:
        _tg_text("🔁 আবার-চেষ্টা: " + ("শেষ ভিডিও ৩০ ঘণ্টার বেশি পুরোনো - নতুন করে প্রকাশ করা হল না।" if age_h > 30 else
                                   "শেষ ভিডিও সব চালু জায়গায় আগেই প্রকাশিত - কিছু করার নেই।"))
        return
    os.makedirs(WORK, exist_ok=True)
    video, thumb = os.path.join(WORK, "retry.mp4"), os.path.join(WORK, "retry.jpg")
    try:
        with requests.get(rec["backup"], stream=True, timeout=600) as r_:
            r_.raise_for_status()
            with open(video, "wb") as f:
                for b in r_.iter_content(1 << 20):
                    f.write(b)
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "20", "-i", video, "-frames:v", "1", thumb])
    except Exception as e:
        _tg_text(f"🔁 আবার-চেষ্টা: ভিডিওর কপি নামানো গেল না ({str(e)[:80]})।")
        return
    done = []
    for d in missing:
        try:
            if d == "youtube" and youtube_ready():
                rec["youtube"] = post_to_youtube(video, thumb, st.get("yt_title") or rec.get("title", ""),
                                                 st.get("yt_description") or rec.get("summary") or "",
                                                 st.get("yt_tags") or [], st.get("lang") or rec.get("lang", "bn"))
                done.append(f"YouTube ✓ ({rec['youtube']})")
            elif d == "facebook":
                rec["facebook"] = post_to_facebook(video, thumb, rec.get("title", ""),
                                                   st.get("fb_description") or rec.get("summary") or "")
                done.append(f"Facebook ✓ ({rec['facebook']})")
        except Exception as e:
            done.append(f"{d} ✗ ({str(e)[:80]})")
    save_history(history)
    if isinstance(ps, dict) and str(rec.get("slot")) in ps:
        for d in ("youtube", "facebook"):
            ps[str(rec["slot"])]["destinations"][d]["id"] = rec.get(d)
        _jsave(PUBLISH_STATE, ps)
    _tg_text("🔁 আবার-চেষ্টার ফল: " + " · ".join(done))


def podcast_notes(story, lang="bn"):
    """V8: the podcast episode's OWN show notes (not the YouTube text): the honest label, the story's summary
    without video-only calls (like / comment / subscribe / links), the true-story sources."""
    import discovery
    cls = STATE.get("story_class") or ("true" if STATE.get("creator_true") else "fiction")
    label = discovery.KIND_BN.get(cls, "") if lang == "bn" else ""
    desc = str(story.get("summary") or story.get("description") or "")
    keep = []
    for ln in desc.splitlines():
        if re.search(r"(?i)https?://|#\S|কমেন্ট|comment|লাইক|like|subscribe|সাবস্ক্রাইব|ফলো|follow|শেয়ার|share|👇|🔔", ln):
            continue
        if ln.strip():
            keep.append(ln.strip())
    out = (f"{label}।\n\n" if label else "") + "\n".join(keep)[:1500]
    if STATE.get("true_sources"):
        out += "\n\nসূত্র:\n" + "\n".join(f"{s_.get('title') or s_.get('site') or ''}: {s_.get('url')}"
                                          for s_ in STATE["true_sources"][:4])
    out += "\n\nচরিত্র ও সংলাপ কাল্পনিক; কণ্ঠ ও ছবি AI-র সাহায্যে তৈরি। Daily Horror Story - প্রতিদিন নতুন বাংলা ভূতের গল্প।"
    return out[:3800]


def old_video_short(history, lang):
    """the scariest 45 seconds of one of our best OLDER videos as a new YouTube Short + Facebook Reel, with 'the
    whole story' link - old videos get new viewers (no new voice needed)"""
    global FONT
    FONT = FONT or find_font(lang)
    now = dt.datetime.now(dt.timezone.utc)
    done = {h.get("from_video") for h in history if h.get("kind") == "old_short"}
    cands = []
    for h in history:
        if h.get("kind") or not h.get("facebook") or not h.get("youtube") or h.get("youtube") in done:
            continue
        try:
            age = (now - dt.datetime.fromisoformat(str(h["date"]))).days
        except Exception:
            continue
        if age >= 7:
            cands.append((extras.score(h.get("stats") or {}), h))
    if not cands:
        log("  old-video short: no older video yet")
        return False
    h = max(cands, key=lambda x: x[0])[1]
    src = h.get("backup") or extras.fb_video_source(h["facebook"])[0]
    if not src:
        return False
    raw = extras.download(src, os.path.join(WORK, "old_raw.mp4"))
    st = extras.scariest_window(raw)
    clean = re.sub(r"\s*[|].*$", "", str(h.get("title", ""))).strip()
    top = os.path.join(WORK, "old_top.png")
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k, (txt, sz, y) in enumerate(((clean[:34], 74, 210), ("পুরো গল্প চ্যানেলে 👆" if lang == "bn" else "पूरी कहानी चैनल पर 👆", 58, 1600))):
        f = font(sz)
        txt = extras.fit_glyphs(txt, FONT)
        while d.textlength(txt, font=f) > 1000 and sz > 30:
            sz -= 4
            f = font(sz)
        d.text(((1080 - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=(255, 214, 90) if k == 0 else (255, 255, 255),
               stroke_width=5, stroke_fill=(0, 0, 0))
    im.save(top)
    out = os.path.join(WORK, "old_short.mp4")
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{st:.1f}", "-t", "45", "-i", raw, "-i", top, "-filter_complex",
         "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2,eq=brightness=-0.15[bg];"
         "[0:v]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[v1];[v1][1:v]overlay=0:0,format=yuv420p[v]",
         "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac",
         "-b:a", "128k", "-r", "30", out])
    os.remove(raw)
    full = f"https://youtu.be/{h['youtube']}"
    title = f"{clean[:60]} 😱 #shorts"
    desc = f"পুরো গল্প এখানে: {full}\n\n#ভূতের_গল্প #BhuterGolpo #HorrorShorts #shorts"
    rec = {"date": now.isoformat(timespec="minutes"), "lang": lang, "kind": "old_short", "from_video": h["youtube"],
           "title": title}
    if youtube_ready() and extras.yt_extra_ok():
        try:
            fr = os.path.join(WORK, "old_frame.jpg")
            run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "20", "-i", out, "-frames:v", "1", fr])
            rec["youtube"] = post_to_youtube(out, fr, title, desc, ["shorts", "bhuter golpo", "horror"], lang)
            log(f"  old-video short on YouTube: {rec['youtube']} (from '{clean[:40]}')")
        except Exception as e:
            log("  old-video short (YouTube) skipped:", str(e)[:150])
    if env("FB_PAGE_TOKEN"):
        try:
            rec["facebook"] = extras.fb_post_reel(out, f"{clean} 😱\n\nপুরো গল্প: https://www.facebook.com/{h['facebook']}") if REUSE_FB() else None
            log("  old-video reel on Facebook:", rec["facebook"])
        except Exception as e:
            log("  old-video reel skipped:", str(e)[:150])
    if rec.get("youtube") or rec.get("facebook"):
        history.append(rec)
        return True
    return False


def weekly_live(history):
    """SATURDAY NIGHT LIVE on YouTube - 'ভূতের রাত': the week's best stories one after another (no new voice),
    with cards between them that greet the people in the live chat by name; the bot also answers in the chat."""
    global FONT
    import threading
    lang = "bn"
    FONT = find_font(lang)
    if MOCK or DRY_RUN or not youtube_ready() or env("YT_LIVE") == "0":
        log("Live: not in this run")
        return
    hours = float(env("LIVE_HOURS") or 2.5)
    now = dt.datetime.now(dt.timezone.utc)
    cands = []
    for h in history:
        if h.get("kind") or not h.get("facebook") or not h.get("youtube"):
            continue
        try:
            age = (now - dt.datetime.fromisoformat(str(h["date"]))).days
        except Exception:
            continue
        if age <= 60:
            cands.append(((age <= 7) * 1000 + extras.score(h.get("stats") or {}), h))
    cands.sort(key=lambda x: -x[0])
    clips, titles, total = [], [], 0.0
    for _s, h in cands:
        if total >= hours * 3600:
            break
        try:
            src = h.get("backup") or extras.fb_video_source(h["facebook"])[0]
            if not src:
                continue
            raw = extras.download(src, os.path.join(WORK, f"lraw_{len(clips)}.mp4"))
            c = extras.live_clip(raw, os.path.join(WORK, f"l_{len(clips):02d}.mp4"))
            os.remove(raw)
            clips.append(c)
            titles.append(re.sub(r"\s*[|].*$", "", str(h.get("title", ""))).strip())
            total += duration(c)
            log(f"  live: {titles[-1][:50]} ({duration(c) / 60:.0f} min)")
        except Exception as e:
            log("  live: a video skipped:", str(e)[:120])
    if len(clips) < 2:
        log("Live: not enough videos - no live tonight")
        return
    bg = os.path.join(WORK, "live_bg.jpg")
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "60", "-i", clips[0], "-frames:v", "1", bg])
    names = []

    def card(k, secs=10.0):
        bn_ = [x for x in names[-8:] if re.search(r"[\u0980-\u09FF]", x)][-4:]
        en_ = [x for x in names[-8:] if not re.search(r"[\u0980-\u09FF]", x)][-4:]
        who = (["লাইভে আছেন"] + ([", ".join(bn_)] if bn_ else []) + ([", ".join(en_)] if en_ else [])) if names \
            else ["আলো নিভিয়ে, হেডফোন লাগিয়ে বসুন"]
        lines = (["ভূতের রাত - লাইভ", "প্রথম গল্প", titles[0][:36]] if k == 0 else
                 ["পরের গল্প", titles[k][:40]]) + who
        sizes_ = [96, 64] + [56] * 4
        img = extras.text_card(bg, lines, os.path.join(WORK, f"card_{k}.jpg"), FONT, sizes=sizes_)
        tmp = os.path.join(WORK, f"c_{k:02d}.tmp.mp4")
        extras.live_card(img, secs, tmp)
        os.replace(tmp, os.path.join(WORK, f"c_{k:02d}.mp4"))
    for k in range(len(clips)):
        card(k)
    lst = os.path.join(WORK, "live.txt")
    with open(lst, "w") as f:
        for k, c in enumerate(clips):
            f.write(f"file 'c_{k:02d}.mp4'\nfile '{os.path.basename(c)}'\n")
    title = "👻 ভূতের রাত - লাইভ | একটানা ভূতের গল্প | Bhuter Golpo Live"
    desc = ("আজ রাতে একটানা সপ্তাহের সেরা ভূতের গল্প। চ্যাটে আপনার নাম লিখুন - পরের গল্পের আগে পর্দায় আপনার নাম "
            "দেখাবে।\n\n" + "\n".join(f"{k + 1}. {t}" for k, t in enumerate(titles)) + "\n\n" + growth_links(lang))
    thumb = extras.text_card(bg, ["👻 ভূতের রাত", "লাইভ", "একটানা ভূতের গল্প"], os.path.join(WORK, "live_thumb.jpg"), FONT)
    try:
        try:                                         # v98: the live starts at 10 PM sharp (cron-job.org starts us early)
            hh_, mm_ = (env("LIVE_AT") or "22:00").split(":")
            at_ = dt.datetime.now(extras.IST).replace(hour=int(hh_), minute=int(mm_), second=0, microsecond=0)
            wait_ = (at_ - dt.datetime.now(extras.IST)).total_seconds()
            if 0 < wait_ <= 45 * 60:
                log(f"Live: everything ready - waiting {wait_ / 60:.0f} min until {hh_}:{mm_}")
                time.sleep(wait_)
        except Exception:
            pass
        bid, rtmp, chat = extras.yt_live_create(title, desc, thumb)
    except Exception as e:
        msg = str(e)
        log("Live could not start:", msg[:300])
        if "liveStreamingNotEnabled" in msg or "not enabled" in msg.lower():
            extras.telegram("⚠️ শনিবারের লাইভ হলো না: আপনার YouTube চ্যানেলে লাইভ এখনো চালু নয়। একবার YouTube Studio-তে "
                            "'Create → Go live' টিপে ফোন নম্বর দিয়ে যাচাই করুন - ২৪ ঘণ্টা পরে লাইভ চালু হয়ে যাবে, তারপর "
                            "bot নিজেই প্রতি শনিবার লাইভ করবে।")
        return
    link = f"https://www.youtube.com/watch?v={bid}"
    log("LIVE:", link)
    extras.telegram(f"🔴 লাইভ শুরু হচ্ছে: {link}")
    extras.tg_channel_post(ASSETS, f"🔴 এখন লাইভ - ভূতের রাত! একটানা সপ্তাহের সেরা গল্প:\n{link}", thumb)
    try:
        if env("FB_PAGE_TOKEN"):
            extras.FEED["priority"] = True           # (the live notice always goes)
            extras.fb_photo(thumb, f"🔴 এখন YouTube-এ লাইভ - ভূতের রাত! একটানা সপ্তাহের সেরা ভূতের গল্প, চ্যাটে আপনার নাম "
                                   f"লিখলে পর্দায় দেখাবে 👻\n{link}")
    except Exception:
        pass
    finally:
        extras.FEED["priority"] = False
    starts, t = [], 0.0
    for c in clips:
        starts.append(t)
        t += 10.0 + duration(c)
    stop = threading.Event()

    def watcher():
        tok, said, t0 = None, 0, time.time()
        while not stop.is_set():
            try:
                if chat:
                    msgs, tok = extras.yt_live_chat(chat, tok)
                    for a, _m in msgs:
                        if a and a not in names:
                            names.append(a)
                            if said < int(env("LIVE_REPLIES") or 8):
                                said += extras.yt_live_say(chat, f"স্বাগতম {a} 🕯️ পরের গল্পের আগে পর্দায় আপনার নাম থাকবে")
                el = time.time() - t0
                for k in range(1, len(clips)):        # the next card: made again with the newest names
                    if starts[k] - 150 <= el < starts[k] - 40:
                        card(k)
            except Exception as e:
                log("  live chat:", str(e)[:80])
            stop.wait(int(env("LIVE_CHAT_SEC") or 120))
    th = threading.Thread(target=watcher, daemon=True)
    th.start()
    try:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-re", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                        "-f", "flv", rtmp], cwd=WORK, timeout=int(hours * 3600 + 3600))
    finally:
        stop.set()
    log(f"Live finished ({t / 60:.0f} min, {len(names)} people in the chat)")
    history.append({"date": now.isoformat(timespec="minutes"), "lang": lang, "kind": "live", "youtube": bid,
                    "title": title, "people": len(names)})
    save_history(history)
    extras.telegram(f"✅ লাইভ শেষ: {t / 60:.0f} মিনিট, চ্যাটে {len(names)} জন। {link}")


def main():
    global FONT, VHS, DRY_RUN
    if env("MODE") == "voice_demo":
        return voice_demo()
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    history = load_history()
    # the two 2.5D tests start BEFORE the run's daily jobs (fan replies, milestone posts, Telegram inbox...):
    # a test answers nobody and posts nothing
    if env("MODE") == "art_test":                    # 2.5D: real AI character parts + background, cut + animated
        return art_test_run()
    if env("MODE") == "char_sheet":                  # original 2D character sheets for YOUR approval (nothing posted)
        return char_sheet_run()
    if env("MODE") == "library_sync":                # engine 2: the permanent character library (no picture is made)
        return library_sync_run()
    if env("MODE") == "hybrid_test":                 # engine 2: hybrid 2D preview (no picture made, nothing posted)
        return hybrid_test_run()
    if env("MODE") == "rig_test":
        return rig_test_run()
    if env("MODE") == "pose_art":
        return pose_art_run()
    if env("MODE") == "engine_audit":                # engine 2 MVP: audit snapshot (nothing made, nothing posted)
        return engine_audit_run()
    if env("MODE") == "asset_qa":                    # engine 2 MVP: identity / cut-out checks of the pose drawings
        return asset_qa_run()
    if env("MODE") == "render_test":                 # engine 2 MVP: 60-second 720p hybrid test video (not posted)
        return render_test_run()
    if env("MODE") == "full_test":                   # a WHOLE story video with the cartoon engine - nothing posted
        DRY_RUN = True
        os.environ["DRY_RUN"] = "1"
        os.environ["FULL_TEST"] = "1"                # (no time slot: the day's real story + slot are left alone)
        os.environ["ANIM_MODE"] = "cartoon"
        os.environ["MODE"] = ""
        log("FULL TEST: the whole story-to-video run with the cartoon engine; NOTHING is posted (dry run)")
        _tg_text("🧪 পুরো গল্পের টেস্ট শুরু (কার্টুন ইঞ্জিন) - কিছু প্রকাশ হবে না; ভিডিও GitHub-এর artifact-এ থাকবে।")
    try:                                             # v67: a video posted earlier whose saving had failed
        repair_lost_posts(history)
    except Exception as e:
        log("  lost-save check skipped:", str(e)[:150])
    if not MOCK and not DRY_RUN:
        try:
            changed = extras.flush_pending(history)    # comments of earlier videos that are live now
            changed = extras.reply_fans(history, env("LANGUAGE") or "bn", kind="horror") or changed   # answer the fans
            if changed:
                save_history(history)
        except Exception as e:
            log("  earlier comments skipped:", str(e)[:120])
    if not MOCK and not DRY_RUN and env("MY_STORIES") != "0":
        try:                                         # every run collects the stories you sent on Telegram
            creator_inbox(bot_status)   # (Telegram keeps a message only 24 hours) + your commands
        except Exception as e:
            log("  Telegram stories not read:", str(e)[:120])
    if not MOCK and not DRY_RUN:
        try:                                         # v112: your own short voice clips
            owner_voice_inbox()
        except Exception as e:
            log("  your voice clips skipped:", str(e)[:120])
        try:                                         # v117: stories you send with 'ধাঁচ' = the pattern; learnt once
            style_inbox()
            style_teacher()
        except Exception as e:
            log("  story style skipped:", str(e)[:120])
        try:                                         # v109: '1 বদলাও' / '2 বদলাও' from Telegram
            change_requests(history)
        except Exception as e:
            log("  change requests skipped:", str(e)[:120])
        for fn_, nm_ in ((watchdog, "missed-story check"), (follower_watch, "follower count"),
                         (lambda h_: seo_backfill(), "search words for older pages")):
            try:                                     # v109
                fn_(history)
            except Exception as e:
                log(f"  {nm_} skipped:", str(e)[:120])
    if not MOCK and not DRY_RUN:
        try:                                         # v76: YouTube replies, fan channel, viewers' voices, milestones
            growth_start(history)
        except Exception as e:
            log("  growth start skipped:", str(e)[:150])
    if env("MODE") == "live":
        return weekly_live(history)
    if env("MODE") == "discover":                    # V8: /discover_now on Telegram - find + report, no video
        return discover_now(history)
    if env("MODE") == "retry":                       # V8: /retry_publish - only the missing destinations
        return retry_publish(history)
    if env("MODE") == "pilot":                       # V8: the 60-second character-animation test (no posting)
        return pilot_run()
    if env("MODE") == "anim_test":                   # Animation Engine V1.0: the 60-second pond test (no posting)
        return anim_test_run()
    if env("MODE") == "story_test":                  # V1.1: the three assistants on real story lines (no posting)
        return story_test_run()
    if paused_now() and not MOCK:
        log("PAUSED from Telegram ('বন্ধ') - no video this time. Send 'চালু' to start again.")
        return
    if not DRY_RUN and not dest_on("youtube") and not dest_on("facebook") and not dest_on("podcast"):
        DRY_RUN = True                               # V8 /autopublish_off: the video is made, nothing is posted
        os.environ["DRY_RUN"] = "1"
        log("AUTO-PUBLISH IS OFF (Telegram) - the video is made and kept as a run artifact, nothing is posted")
        _tg_text("⏸️ স্বয়ংক্রিয় প্রকাশ বন্ধ আছে - এবারের ভিডিও তৈরি হবে কিন্তু কোথাও প্রকাশ হবে না "
                 "(GitHub-এ ৩ দিন রাখা থাকবে)। চালু করতে: /autopublish_on")
    if env("MODE") in ("write", "assets", "cartoon_prep") and not MOCK and not DRY_RUN:
        try:                                         # 30 Nov 2026: your voice clips are taken at night too (they used
            owner_voice_inbox()                      # to wait for the next video run - up to 9 hours)
        except Exception as e:
            log("  your voice clips skipped:", str(e)[:120])
    if env("MODE") == "write":                       # v110: the 2 AM run - ONLY the day's two stories, written + saved
        return write_day_stories(history)
    if env("MODE") in ("assets", "cartoon_prep"):    # 23 Nov 2026: 4 AM - ONLY the new characters of the day's stories
        return cartoon_prep_run()
    global SLOT
    SLOT = None if env("MODE") in ("amavasya", "compilation") or env("FULL_TEST") == "1" else extras.current_slot(TRIGGERS)
    extras.plan_publish(SLOT)
    if env("MODE") == "compilation":
        try:                                         # v68: Sunday night - the week in numbers on Telegram
            weekly_report(history)
        except Exception as e:
            log("  weekly report skipped:", str(e)[:150])
        return make_compilation(history)
    # automatic runs (GitHub's clock or the cron-job.org clock) must not post twice for one time slot
    if env("MODE") == "amavasya" and env("AMAVASYA_MIDNIGHT") != "1":
        log("The Amavasya special now comes at 8 PM on the Amavasya night - nothing to do at midnight. "
            "(The 23:55 job on cron-job.org can be deleted.)")
        return
    if env("MODE") == "amavasya" and not extras.is_amavasya_night():
        log("Not an Amavasya night - nothing to do.")
        return
    if env("MODE") != "amavasya" and (env("EVENT") == "schedule" or env("MODE") == "auto") and (extras.slot_done(history, SLOT) or (not SLOT and recently_posted(history, hours=2))):
        log("A video for this time slot was already posted - this backup run has nothing to do.")
        return
    if env("ONE_A_DAY") == "1" and SLOT and str(SLOT).endswith(f"@{NOON}") and env("MODE") in ("", "auto", "story"):
        # 30 Nov 2026: the owner's switch (repo variable ONE_A_DAY=1): one careful video a day, at 8 PM - fewer,
        # better videos are the strongest answer to YouTube's 'mass-produced content' rule
        log(f"ONE_A_DAY=1: only the {EVENING}:00 video is made - nothing to do for {NOON}:00.")
        return
    if (env("EVENT") == "schedule" or env("MODE") == "auto") and SLOT and "@" in str(SLOT):
        d_, h_ = str(SLOT).split("@")
        post_at = dt.datetime.fromisoformat(d_).replace(hour=int(h_), tzinfo=extras.IST)
        if dt.datetime.now(extras.IST) - post_at > dt.timedelta(hours=2):
            log(f"This run is for {SLOT}, which is long over - nothing to do (the next story comes at "
                f"{EVENING}:00).")
            return
    try:
        ensure_map_page(history)                     # v63: the ghost map website (made once, in the docs folder)
    except Exception as e:
        log("  ghost map website skipped:", str(e)[:150])
    if not MOCK:
        try:
            extras.refresh_stats(history)            # learn which stories people liked
            if extras.yt_title_test(history, thumb_dir=THUMB_B):   # a weak video: 2nd title + thumbnail (once)
                save_history(history)
        except Exception as e:
            log("  stats skipped:", str(e)[:150])
    slot_hour = int(str(SLOT).split("@")[1]) if SLOT and "@" in str(SLOT) else EVENING
    if slot_hour == MORNING and env("MODE") != "amavasya" and env("MORNING_TEASERS") != "0":
        return morning_teasers(history)              # no morning story: the morning makes the day's two teasers
    STATE["slot_hour"] = slot_hour
    global LONG_MIN
    if not os.environ.get("HORROR_MINUTES"):
        LONG_MIN = SLOT_MINUTES.get(slot_hour, LONG_MIN)
        if env("MODE") == "amavasya":                 # the monthly midnight special: a little shorter, so the
            LONG_MIN = 18.0                           # day's Gemini voice limit still covers the next videos
    log(f"Story length for this time: about {LONG_MIN:.0f} minutes")
    plan = load_plan(SLOT)
    if plan:                                         # written this morning (its teaser is already out)
        log(f"Using the story written this morning for this time: {plan['story'].get('title', '')}")
        STATE.update(plan.get("state") or {})
        SCRIPTS.update(plan.get("scripts") or {})
        VHS, LONG_MIN = bool(plan.get("vhs")), float(plan.get("long_min") or LONG_MIN)
        plan["shout_names"], plan["shout_ids"] = right_answers(history)
    else:
        arm_ = length_arm(dt.datetime.now(extras.IST).date().isoformat(), slot_hour, history) \
            if env("MODE") not in ("amavasya",) else None
        if arm_:
            LONG_MIN = minutes_for(arm_, LONG_MIN)
            STATE["len_arm"] = arm_
            log(f"  length test: this story is {'SHORT' if arm_ == 'short' else 'LONG'} ({LONG_MIN:.0f} min)")
        plan = choose_and_write(slot_hour, history)
        if SLOT and not MOCK:                          # a re-run after a failure uses this story, no new writing
            try:
                save_plan(SLOT, json.loads(json.dumps(plan, ensure_ascii=False, default=list)))
                push_now([PLANS_FILE, MY_STORIES], f"story written for {SLOT}")
            except Exception as e:
                log("  story not saved for a re-run:", str(e)[:120])
    (cat, classic, festival, fmt, lang, outline, part, prev, shout_ids, shout_names, special, story, theme, total, viewer) = (plan.get(k) for k in ('cat', 'classic', 'festival', 'fmt', 'lang', 'outline', 'part', 'prev', 'shout_ids', 'shout_names', 'special', 'story', 'theme', 'total', 'viewer'))
    classic = tuple(classic) if classic else None
    L = LANGS[lang]
    FONT = find_font(lang)
    STATE["special"] = special
    clean_story_text(story)
    if env("REPEAT_CHECK") != "0":
        try:
            repeat_idea_check(story, lang)
        except Exception as e:
            log("  repeat idea check skipped:", str(e)[:120])
    try:
        fix_language(story, lang)
        purify_spoken_language(story, lang)
    except Exception as e:
        log("  language purifier skipped:", str(e)[:120])
    try:
        character_dialect_pass(story, lang)
    except Exception as e:
        log("  character dialect pass skipped:", str(e)[:120])
    honest_meta(story, lang)                          # v112 (also for stories written before this rule)
    sync_sounds(story)
    fix_speakers(story)
    NAME_LOCAL.update({str(c["name"]).lower(): str(c.get("name_local") or c["name"]) for c in story["characters"]})
    ensure_intros(story, cold=env("COLD_OPEN") == "1")
    dedupe_story(story)                               # second full-story pass after intros so nothing ever doubles
    try:
        production_blueprint_with_writer_loop(story, lang)
    except Exception as e:
        log("  production assistant blueprint skipped:", str(e)[:120])
    if not MOCK and not DRY_RUN:
        try:                                         # v82: Sunday night - the week's best viewer comment, read aloud
            add_best_comment(story, history, lang, slot_hour)
        except Exception as e:
            log("  best comment skipped:", str(e)[:120])
    ensure_ghost_laughs(story)
    mark_reveals(story)
    continues = bool(part) and part < total          # this part ends on a cliffhanger, the next part comes on
    story.pop("choice", None)                        # ... this category's next day
    series_id = (((prev or {}).get("series_id") or (prev or {}).get("created")) if part >= 2 else
                 (dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes") if part == 1 else None))
    if special in SERIES_IDS:                        # always the same faces for our recurring heroes
        fixed = series_cast(special, theme, STATE.get("crossover") or (prev or {}).get("crossover"))
        names = {c["name"].lower(): c for c in fixed}
        story["characters"] = [names.get(str(c.get("name", "")).lower(), c) for c in story.get("characters", [])]
        for b in fixed:
            if b["name"].lower() not in [str(c.get("name", "")).lower() for c in story["characters"]]:
                story["characters"].append(b)
    if part >= 2:                                    # same people and place as part 1 (+ anyone new who speaks)
        old = {str(c.get("name", "")).lower() for c in prev["characters"] or []}
        story["characters"] = list(prev["characters"] or []) + [c for c in story.get("characters", [])
                                                                if str(c.get("name", "")).lower() not in old]
        story["setting"] = prev["setting"]
    title = story["title"].strip()[:85]
    if part >= 2 and (prev or {}).get("title"):     # every part of one story carries the same name
        title = str(prev["title"]).strip()[:85]
    if part:                                         # (9 Nov 2026: '... | পর্ব ১ | পর্ব ১' - said twice in the video)
        title = re.sub(r"\s*[|(\[\-–:]?\s*(?:পর্ব|भाग|part|episode)\s*[#নং]*\s*[০-৯0-9]+\s*[)\]]?\s*$", "",
                       title, flags=re.I).strip() or title
    if part:
        pn = str(part).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else str(part)
        title = f"{title} | {L['part'].format(n=pn)}"
    if special == "bhairab":
        case_no = (prev or {}).get("case_no") or 1 + sum(1 for h in history if h.get("special") == "bhairab" and not (h.get("part") or 0) > 1)
        title = f"{L['bhairab'].format(n=case_no)}: {no_series_name(title, 'bhairab')}"[:95]
        STATE["case_no"] = case_no
        story["_playlist"] = L["bhairab_pl"]
    elif special == "taranath":
        case_no = (prev or {}).get("case_no") or 1 + sum(1 for h in history if h.get("special") == "taranath" and not (h.get("part") or 0) > 1)
        title = f"{L['taranath'].format(n=case_no)}: {no_series_name(title, 'taranath')}"[:95]
        STATE["case_no"] = case_no
        story["_playlist"] = L["taranath_pl"]
    elif special == "karna":
        case_no = (prev or {}).get("case_no") or 1 + sum(1 for h in history if h.get("special") == "karna" and h.get("lang") == lang
                                                         and not (h.get("part") or 0) > 1)
        title = f"{L['karna'].format(n=case_no)}: {no_series_name(title, 'karna')}"[:95]
        STATE["case_no"] = case_no
        story["_playlist"] = L["karna_pl"]
    elif special in NEW_SERIES:
        case_no = (prev or {}).get("case_no") or 1 + sum(1 for h in history if h.get("special") == special
                                                         and h.get("lang") == lang)
        title = f"{L[special].format(n=case_no)}: {no_series_name(title, special)}"[:95]
        STATE["case_no"] = case_no
        story["_playlist"] = L[special + "_pl"]
    elif special == "amavasya":
        title = f"{L['amavasya']}: {title}"[:95]
    elif special == "classic" and classic:
        k = 0 if lang == "bn" else 1
        title = f"{classic[3][k]} | {classic[1][k]}"[:95]
    story["_theme_pl"] = theme_playlist(lang, cat, special, festival, bool(story.get("true_label")))
    if story.get("true_label"):
        title = extras.true_title(title, lang)
    log("Title:", title)
    STATE["story_words"] = sum(len(str(ln.get("text", "")).split()) for sc_ in story.get("scenes") or []
                               for ln in sc_.get("lines") or [])
    used_names = names_in_story(story)               # v63: viewers who asked to be in a story
    if STATE.get("viewer_names"):
        log("  viewers' names in the story: " + (", ".join(p[1] for p in used_names) or "none made it in"))
    with open(os.path.join(WORK, "story.json"), "w", encoding="utf-8") as f:
        json.dump(story, f, ensure_ascii=False, indent=1)

    cast = Cast(story)
    voices = Voices(lang, cast)
    for c in cast.chars.values():
        log(f"  {c['name']} ({c['gender']}, {c['age']}, {c['kind']}) -> voice {voices.map[c['name'].lower()][:3]}")
    seed = random.randint(1, 1_000_000)
    scenes = story["scenes"][:120]         # never cut the story short

    char_mode = None
    _am = env("ANIM_MODE").strip().lower()
    if (_am == "cutout" and env("PAINTED_2D") != "0"):
        try:
            log("Legacy Cutout Character Studio active (ANIM_MODE=cutout)")
            char_mode = prepare_character_mode(story, scenes, cast, seed)
        except Exception as e:
            log("  cutout character mode failed - falling back:", str(e)[:200])
            char_mode = None
    use_25d = cartoon25d_on() and not char_mode
    if use_25d:
        log("Realistic Cinematic Shot-by-Shot Painted 2.5D Engine active (full-frame painted shots + refined 3-plane parallax)")
    tv_ep = None
    if _am == "tvtoon" and not use_25d and not char_mode:
        try:
            from tvtoon import bot as tvbot
            tv_ep = tvbot.plan(story)
            _enhance_tvtoon_episode(tv_ep, story)
            log(f"Cartoon (tvtoon Hybrid 2.5D): {len(tv_ep['scenes'])} scenes, cast " +
                ", ".join(f"{k}={v['actor']}" for k, v in tv_ep.get("cast", {}).items()))
        except Exception as e:
            log("  cartoon plan failed - the classic pictures are made instead:", str(e)[:200])
            tv_ep = None

    _pre_dir = _cinematic_slot_dir(SLOT or dt.datetime.now(extras.IST).strftime("%Y-%m-%d@%H"))
    if not tv_ep and not char_mode:
        _pre_cast = os.path.join(_pre_dir, "cast.jpg")
        if use_25d and os.path.exists(_pre_cast) and os.path.getsize(_pre_cast) > 2000:
            shutil.copy(_pre_cast, os.path.join(WORK, "cast.jpg"))
            cast.ref = os.path.join(WORK, "cast.jpg")
            log("Cast reference picture loaded from pre-built cinematic cache")
        else:
            log("Cast reference picture")
            if not make_cast_sheet(cast, os.path.join(WORK, "cast.jpg"), seed):
                log("  no cast picture - using text descriptions only")

    # Rich cinematic shot-by-shot budget (CF account 1 + CF account 2 + Agnes AI backup)
    budget = int(env("MAX_IMAGES") or (64 if LONG_MIN > 16 else 48))
    scene_lines = [[ln for ln in (s.get("lines") or []) if str(ln.get("text", "")).strip()] for s in scenes]
    total_lines = sum(len(x) for x in scene_lines) or 1
    imgs, shots_per_scene, last_ok, count = [], [], None, 0
    try:
        recap_pics = recap_frames(history, series_id, part, lang)
    except Exception as e:
        recap_pics = []
        log("  recap pictures skipped:", str(e)[:120])
    for i, (s, lines) in enumerate(zip(scenes, scene_lines)):
        if tv_ep:                                    # Hybrid 2.5D: 2.5D illustrated story BG + live animated cast
            try:
                sc_tv = tv_ep["scenes"][min(i, len(tv_ep["scenes"]) - 1)]
                if (
                    env("HYBRID_25D_BG") != "0"
                    and not sc_tv.get("vehicles")
                    and sc_tv.get("location") not in ("boat", "train_inside", "bus_inside", "tram_inside")
                    and not CF_QUOTA_OUT
                ):
                    bg_25 = os.path.join(WORK, f"tv_bg25_{i:02d}.jpg")
                    try:
                        import cartoon25d as _c25bg
                        bg_style = _c25bg.CARTOON25D_STYLE
                    except Exception:
                        bg_style = ART_STYLE
                    _ps_props = ", ".join((s.get("production_spec") or {}).get("props") or [])
                    _props_txt = f" Key objects and details present: {_ps_props}." if _ps_props else ""
                    bg_prompt = (
                        f"Empty background environment illustration only, NO people, NO characters, NO faces, NO figures. "
                        f"{s.get('place', '')}. {story.get('setting', '')}.{_props_txt} {s.get('action', '')[:160]}. Style: {bg_style}."
                    )
                    if make_image(cast, bg_prompt, s.get("place", ""), [], bg_25, seed + 700 + i):
                        sc_tv.setdefault("world", {})["_bg_image"] = bg_25
                p_ = tvbot.still(tv_ep, i, os.path.join(WORK, f"tv_still_{i:02d}.jpg"), W, H)
                shots_per_scene.append([p_] * max(1, len(lines)))
                imgs.append(p_)
                continue
            except Exception as e:
                log(f"  cartoon picture {i + 1} failed - a classic picture:", str(e)[:150])
        if char_mode:                                # (the empty background of this place is the scene's picture)
            shots_per_scene.append([char_mode["bgs"][i][0]] * max(1, len(lines)))
            imgs.append(char_mode["bgs"][i][0])
            continue
        want = max(1, min(len(lines), round(len(lines) * budget / total_lines))) if lines else 1
        groups = [lines[round(g * len(lines) / want):round((g + 1) * len(lines) / want)] for g in range(want)] or [[]]
        scene_shots = []
        _pspec = s.get("production_spec") if isinstance(s.get("production_spec"), dict) else {}
        _ps_props = ", ".join(str(x) for x in (_pspec.get("props") or [])[:6] if x)
        _ps_lines = {int(ls_["line"]): ls_ for ls_ in (_pspec.get("line_specs") or [])
                     if isinstance(ls_, dict) and isinstance(ls_.get("line"), int)}
        for g, grp in enumerate(groups):
            count += 1
            p = os.path.join(WORK, f"shot_{i:02d}_{g:02d}.jpg")
            first = key_line(grp) if grp else {}           # the line this picture must show
            pic = first.get("image") if isinstance(first.get("image"), dict) else {}
            first_idx = lines.index(first) if first in lines else -1
            ls_meta = _ps_lines.get(first_idx) or {}
            action = pic.get("prompt") or ls_meta.get("visual_detail") or first.get("shot") or s.get("action", "")
            if _ps_props and _ps_props.lower() not in action.lower():
                action = f"{action}. Key story objects visible: {_ps_props}"
            said = " ".join(str(x.get("en", "")).strip() for x in grp if x.get("en"))[:420]
            if said:                                     # the picture shows exactly what these words tell
                action = (f"{action}. It must show exactly what is being told: \"{said}\". Same place, time of "
                          f"day and light as the story ({s.get('place', '')})")
            names = pic.get("characters") if isinstance(pic.get("characters"), list) else s.get("characters")
            people = [x for x in (pic.get("people") or []) if isinstance(x, dict) and x.get("name")]
            if use_25d:
                # Focus each 2.5D shot on at most 2 characters (active speaker + listener) so 3-layer parallax works cleanly
                spk_name = str(first.get("speaker") or "").strip()
                spk_valid = spk_name if spk_name and not spk_name.lower().startswith("narrat") else ""
                if people and len(people) > 2:
                    if spk_valid:
                        pri = [x for x in people if str(x["name"]).lower() == spk_valid.lower()]
                        rest = [x for x in people if str(x["name"]).lower() != spk_valid.lower()]
                        people = (pri + rest)[:2]
                    else:
                        people = people[:2]
                elif not people and isinstance(names, list) and len(names) > 2:
                    if spk_valid:
                        pri = [n_ for n_ in names if str(n_).lower() == spk_valid.lower()]
                        rest = [n_ for n_ in names if str(n_).lower() != spk_valid.lower()]
                        names = (pri + rest)[:2]
                    else:
                        names = names[:2]
            if people:                                   # exact poses first: the picture model follows them best
                side_ = lambda x: (0 if "left" in str(x.get("where", "")).lower() else
                                   2 if "right" in str(x.get("where", "")).lower() else 1)
                people = sorted(people, key=side_)
                n_ = len(people)
                desc = "; ".join(
                    f"{x['name']} is {x.get('pose', '')} {x.get('where', '')}, {x.get('doing', '')}, face: {x.get('feeling', '')}"
                    for x in people[:4])
                framing_25d = (" " + _cinematic_framing_directive(g, len(groups), first, people, s.get("mood", "creepy"))) if use_25d else ""
                action = (f"EXACTLY {n_} {'figure' if n_ == 1 else 'figures'} in the picture, no one else, nobody "
                          f"appears twice. {desc}.{framing_25d} {action}")
                names = [x["name"] for x in people]
            elif use_25d and isinstance(names, list) and 1 <= len(names) <= 2:
                n_ = len(names)
                framing_25d = _cinematic_framing_directive(g, len(groups), first, names, s.get("mood", "creepy"))
                action = f"{framing_25d} EXACTLY {n_} {'figure' if n_ == 1 else 'figures'} in the picture ({', '.join(names)}). {action}"
            elif use_25d:
                action = f"{_cinematic_framing_directive(g, len(groups), first, [], s.get('mood', 'creepy'))} {action}"
            _pre_shot = os.path.join(_pre_dir, f"shot_{i:02d}_{g:02d}.jpg")
            if i == 0 and g < len(recap_pics) and len(groups) > len(recap_pics):   # v70: the last part's own pictures
                log(f"Picture {count} (scene {i + 1}, shot {g + 1}/{len(groups)}) [recap]")
                p = recap_pics[g]
            elif use_25d and os.path.exists(_pre_shot) and os.path.getsize(_pre_shot) > 2000:
                shutil.copy(_pre_shot, p)
                last_ok = p
                log(f"Picture {count} (scene {i + 1}, shot {g + 1}/{len(groups)}) [loaded from cache]")
            elif make_image(cast, action, s.get("place", ""), names, p, seed + count * 13):
                last_ok = p
            elif scene_shots:
                p = scene_shots[-1]                      # reuse; the camera move makes it look different
            elif last_ok:
                p = last_ok
            else:
                p = None
            scene_shots += [p] * max(1, len(grp))
        shots_per_scene.append(scene_shots)
        imgs.append(next((x for x in scene_shots if x and x not in recap_pics), None)
                    or next((x for x in scene_shots if x), None))
    first_ok = next((p for p in imgs if p and p not in recap_pics), None) or next((p for p in imgs if p), None)
    if not first_ok:
        if CF_QUOTA_OUT:
            extras.telegram("⚠️ Daily Horror Story: today's free picture limit is used up - this video was skipped. "
                            "It resets at 5:30 AM India time.")
            log("STOPPED: today's free Cloudflare picture limit is used up on every account. "
                "Nothing was posted. It resets every day at 5:30 AM India time; the next run will work.")
            sys.exit(0)
        raise RuntimeError("No pictures could be made (check CF_ACCOUNT_ID / CF_API_TOKEN).")
    imgs = [p or first_ok for p in imgs]
    shots_per_scene = [[x or imgs[i] for x in sh] for i, sh in enumerate(shots_per_scene)]

    global GHOST_FACE
    hidden = 0
    gchar = next((c for c in cast.chars.values() if c["kind"].startswith("ghost")), None)
    gface = os.path.join(WORK, "ghost_face.jpg")
    if gchar and make_image(cast, f"extreme close-up of {gchar['name']}'s terrifying face staring straight into the "
                            "camera, wide glowing eyes, emerging from pure black darkness, plain pitch-black background",
                            "", [gchar["name"]], gface, seed + 1):
        import cv2
        gf = cv2.imread(gface)
        gf = cv2.resize(gf, (W, H)).astype("float32") * np.array([0.75, 0.75, 1.2], "float32")
        GHOST_FACE = np.clip(gf, 0, 255)
        # "find the ghost": hide the face faintly in 3-4 pictures that are shown only once
        rnd_h = np.random.default_rng(seed)
        flat = [p for sh in shots_per_scene[2:] for p in dict.fromkeys(sh)]
        once = [p for p in flat if sum(sh.count(p) for sh in shots_per_scene) == 1]
        for p in list(rnd_h.permutation(once))[:int(rnd_h.integers(3, 5))] if once else []:
            hp = p.replace(".jpg", "_h.jpg")
            try:
                extras.hide_ghost(p, gface, hp, rnd_h)
                shots_per_scene = [[hp if x == p else x for x in sh] for sh in shots_per_scene]
                hidden += 1
                HIDDEN_PICS.append(hp)
            except Exception as e:
                log("  hide ghost:", str(e)[:100])
        log(f"Ghost face ready; hidden in {hidden} pictures")

    thumb_base = os.path.join(WORK, "thumb_base.jpg")
    # poster-style thumbnail: the same formula every time, only the people, the ghost and the moment change
    t_prompt, tkind, hero, gname, ti = thumb_plan(story, cast, special, cat)
    if env("POSTER_STYLE") not in ("old", "words"):
        log(f"Thumbnail formula: {tkind}")
    STATE["thumb_src"] = "bot"
    if premade_thumb(SLOT, thumb_base):              # v68: made this morning (best model + Gemini's pick)
        STATE["thumb_src"] = "bot_morning"
    elif not extras.hq_image(t_prompt, thumb_base, seed):
        if not make_image(cast, t_prompt, "", [n for n in (hero, gname) if n], thumb_base, seed):
            gf_ = os.path.join(WORK, "ghost_face.jpg")
            shutil.copy(gf_ if os.path.exists(gf_) else first_ok, thumb_base)   # the ghost is always on it
    thumb = os.path.join(WORK, "thumbnail.jpg")
    series_bn = series_label(special, L)
    big = re.sub(r"[^\w\sঀ-৿ऀ-ॿ!?,।'’-]", " ", re.sub(r"\s*\|.*$", "", title))   # the title on the thumbnail
    big = re.sub(r"\s{2,}", " ", re.sub(r"[0-9০-৯०-९]+", " ", big)).strip()   # the poster font has no digits
    sub = str(story.get("tagline") or story.get("thumbnail_text") or story.get("episode_name") or "").strip()   # ... + tag line
    # ONLY the Bengali title on the picture (your formula); a small line only for the part number / true story
    own = re.sub(r"\s*\|.*$", "", title).strip()
    if ":" in own:                                   # 'কর্ণপিশাচিনী #2: নিশির ডাক' -> the story's own name
        own = own.split(":", 1)[1].strip() or own
    bn_part = (str(part).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else str(part))
    small = " · ".join(x for x in (
        extras.TRUE_LABEL.get(lang, extras.TRUE_LABEL["bn"]) if story.get("true_label") else "",
        series_bn or "", L["part"].format(n=bn_part) if part else "") if x)
    title_done = False
    # YouTube's advice (8 Nov 2026): 2-4 BIG words that ADD to the title (a question, a warning) - not the title again
    tw = own if env("THUMB_WORDS") == "title" else extras.thumb_words(story, title)
    if env("POSTER_STYLE") not in ("old", "words"):
        try:
            extras.title_poster(thumb_base, tw, thumb, tkind, small=small, fallback_font=FONT)
            extras.title_poster(thumb_base, tw, os.path.join(WORK, "thumbnail_portrait.jpg"), tkind, small=small,
                                portrait=True, fallback_font=FONT)
            try:                                     # a SECOND thumbnail (used only if the video gets few views):
                mir = os.path.join(WORK, "thumb_base_b.jpg")   # the picture mirrored, the title's own words
                Image.open(thumb_base).convert("RGB").transpose(Image.FLIP_LEFT_RIGHT).save(mir, quality=92)
                tb_title = re.sub(r"\s*\|.*$", "", str(story.get("title_b") or "")).strip() or own
                tb_title = tb_title if tb_title != tw else own
                extras.title_poster(mir, tb_title, os.path.join(WORK, "thumbnail_b.jpg"),
                                    "h_closeup" if tkind != "h_closeup" else "h_cinematic", small=small, fallback_font=FONT)
            except Exception as e:
                log("  second thumbnail skipped:", str(e)[:100])
            title_done = True
            log(f"Thumbnail words: '{tw}'" + (f" + '{small}'" if small else ""))
        except Exception as e:
            log("  thumbnail title failed, the older poster:", str(e)[:120])
    try:                                             # the channel's own poster style (see extras.horror_poster)
        if title_done:
            raise _Saved()
        if env("POSTER_STYLE") == "old":
            raise RuntimeError("old style asked")
        gname_ = next((c["name"] for c in cast.chars.values() if c["kind"].startswith("ghost")), "")
        words = extras.poster_words(title, ti.get("place") or story.get("setting", ""), gname_, lang,
                                    env("GEMINI_API_KEY"), gemini_models(env("GEMINI_API_KEY")) if env("GEMINI_API_KEY") else None)
        if story.get("true_label"):
            banner = extras.TRUE_LABEL.get(lang, extras.TRUE_LABEL["bn"])
        elif part:
            banner = (f"{series_bn} · " if series_bn else "") + L["part"].format(
                n=str(part).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else part)
        else:
            banner = re.sub(r"\s+", " ", sub)[:28]
        extras.horror_poster(thumb_base, words, banner, thumb, FONT)
        extras.horror_poster(thumb_base, words, banner, os.path.join(WORK, "thumbnail_portrait.jpg"), FONT,
                             portrait=True)
        log(f"Poster: {' / '.join(v for v in words.values() if v)} | {banner}")
        try:                                         # a SECOND thumbnail (used only if the video gets few views)
            mir = os.path.join(WORK, "thumb_base_b.jpg")
            Image.open(thumb_base).convert("RGB").transpose(Image.FLIP_LEFT_RIGHT).save(mir, quality=92)
            words_b = extras.poster_words(story.get("title_b") or title, ti.get("place") or story.get("setting", ""),
                                          gname_, lang)            # no extra Gemini call: cut from the 2nd title
            extras.horror_poster(mir, words_b, banner, os.path.join(WORK, "thumbnail_b.jpg"), FONT)
        except Exception as e:
            log("  second thumbnail skipped:", str(e)[:100])
    except _Saved:
        pass
    except Exception as e:
        log("  channel poster failed, the older poster:", str(e)[:120])
        try:
            extras.poster_thumbnail(thumb_base, big, sub, thumb, "horror", FONT)
        except Exception as e2:
            log("  poster thumbnail failed, simple one:", str(e2)[:120])
            make_thumbnail(thumb_base, story.get("thumbnail_text") or title, thumb, L["label"])
    if SLOT and not MOCK:                            # v68: YOUR picture from Telegram ('1' = 2 PM, '2' = 8 PM)
        try:
            thumb_inbox()                            # (the pictures sent until this very minute)
            if apply_user_thumb(SLOT, thumb, tw, small, tkind):
                STATE["thumb_src"] = "user"
            mark_thumb_made(SLOT)
        except Exception as e:
            log("  your Telegram thumbnail skipped:", str(e)[:150])

    clean_title = re.sub(r"[^\w\sऀ-ॿঀ-৿,।!?-]", "", title).strip()
    page = env(f"PAGE_NAME_{lang.upper()}") or env("PAGE_NAME") or L["page_default"]
    g = story.get("guess") if isinstance(story.get("guess"), dict) else {}
    gopts = [str(o).strip() for o in (g.get("options") or []) if str(o).strip()][:3]
    if (not NO_BAIT and not continues and not str(story.get("mystery_answer", "0")).strip()[:1] in "123" and g.get("question")
            and len(gopts) == 3 and str(g.get("answer", "")).strip()[:1] in ("1", "2", "3") and len(scenes) >= 4):
        mid = scenes[len(scenes) // 2 - 1]           # the viewers guess at the middle: comment 1, 2 or 3
        mid.setdefault("lines", []).append({"speaker": "narrator", "emotion": "eerie", "text": L["guess_line"].format(
            q=str(g["question"]).strip(), o1=gopts[0], o2=gopts[1], o3=gopts[2])})
        story["mystery_answer"] = int(str(g["answer"]).strip()[0])
        log(f"Viewers' guess at scene {len(scenes) // 2}: answer {story['mystery_answer']}")
    # COLD OPEN: viewers decide in 3 seconds - the video starts INSIDE the story (its first, most gripping scene);
    # the show's short title with its sound comes right after it, then the rest of the story
    if special == "classic" and classic:
        kk = 0 if lang == "bn" else 1
        tline = L["title_classic"].format(writer=bn_of(classic[1][0]) if lang == "bn" else classic[1][1],
                                          title=classic[3][kk])
    else:
        # short: the show's name and category are written at the top of the screen - no slow spoken intro
        tline = (L["title_karna"].format(title=clean_title) if special == "karna" else f"{clean_title}।")
        if story.get("true_label"):                  # the narrator says it: based on true events
            lab = extras.TRUE_LABEL.get(lang, extras.TRUE_LABEL["bn"])
            base = re.sub(r"[^\w\sऀ-ॿঀ-৿,।!?-]", "", re.sub(r"\s*\|.*$", "", title)).strip()
            tline = f"{lab}... {base}।"
    if district_line(lang):                          # v63: 'আপনাদের ভোটে এ সপ্তাহের জেলা: পুরুলিয়া।'
        tline = f"{tline.rstrip()} {district_line(lang)}"
        log(f"  title line: {tline}")
    door_, bye_ = "", ""
    if special != "classic" and env("VARIED_ENDS") != "0":
        try:                                          # 30 Nov 2026: this story's own door and goodbye
            door_, bye_ = story_door_goodbye(story, lang, history)
            tline = f"{door_.rstrip('।.')}... {tline}" if door_ and not tline.startswith(door_[:8]) else tline
            log(f"  this story's own opening: {door_} | goodbye: {bye_}")
        except Exception as e:
            log("  story's own opening / goodbye skipped:", str(e)[:100])
    title_line = {"speaker": "narrator", "emotion": "eerie", "text": tline}
    try:                                              # v112: a real person - YOU - opens the story
        ov_ = owner_intro_wav()
        if ov_:
            title_line["pre_audio"] = ov_
    except Exception as e:
        log("  your voice intro skipped:", str(e)[:100])
    parts = [{"image": thumb_base, "lines": [title_line],
              "sounds": ["wind"], "mood": "creepy", "voices": voices, "title_part": True}]
    for k_, (img, s, sh) in enumerate(zip(imgs, scenes, shots_per_scene)):
        parts.append({"image": img, "shots": sh, "lines": s.get("lines", []), "sounds": s.get("sounds", []),
                      "ambience": s.get("ambience", []), "mood": s.get("mood", "creepy"), "voices": voices,
                      "place": f"{s.get('place', '')} {story.get('setting', '')}"})
        if use_25d:
            parts[-1]["cartoon25d"] = {
                "place": f"{s.get('place', '')} {story.get('setting', '')}",
                "ambience": s.get("ambience", []),
                "ghost_names": [c["name"] for c in cast.chars.values() if c["kind"].startswith("ghost")],
            }
        elif tv_ep:
            parts[-1]["tvtoon"] = k_
        elif char_mode:
            parts[-1]["comp"] = {
                "scene": s,
                "index": k_,
                "bg": char_mode["bgs"][k_],
                "records": char_mode["records"],
                "by_name": char_mode["by_name"],
                "props": (char_mode.get("props") or {}).get(k_, []),
            }
        elif env("ANIM_MODE") == "cartoon":          # V1.1: the cartoon engine + the three story assistants
            if not story.get("cartoon_cast"):        # (a story written now, not at 2 AM: designed here)
                design_story_cast(story)
            parts[-1]["engine"] = {"chars": [c for c in (story.get("characters") or []) if isinstance(c, dict)],
                                   "designs": story.get("cartoon_cast") or {}}
    hk = None if env("HOOK_OPEN") == "0" else cold_open_hook(scenes, story, lang)
    cold = False
    if hk:                                         # 1) the gripping moment, 2) the title, 3) the story from its start
        hi, hlines = hk
        himg = (shots_per_scene[hi][0] if shots_per_scene[hi] else imgs[hi])
        parts.insert(0, {"image": himg, "lines": hlines, "sounds": [], "mood": "scary", "voices": voices,
                         "hook_part": True})
        if use_25d:
            parts[0]["cartoon25d"] = {
                "place": f"{scenes[hi].get('place', '')} {story.get('setting', '')}",
                "ambience": scenes[hi].get("ambience", []),
                "ghost_names": [c["name"] for c in cast.chars.values() if c["kind"].startswith("ghost")],
            }
        elif char_mode:
            parts[0]["comp"] = {
                "scene": scenes[hi],
                "index": hi,
                "bg": char_mode["bgs"][hi],
                "records": char_mode["records"],
                "by_name": char_mode["by_name"],
                "props": (char_mode.get("props") or {}).get(hi, []),
            }
        elif tv_ep:                                    # the gripping moment as a cartoon too
            parts[0]["tvtoon"] = hi
        cold = True
        log(f"Hook at the start (from scene {hi + 1}): {str(hlines[0].get('text', ''))[:80]}")
        if env("TENSION_BRIDGE") == "1":             # (13 Nov 2026: OFF - the same 3 lines came in every story)
            bridges = (["কিন্তু কীভাবে শুরু হয়েছিল এই সব? ফিরে যেতে হবে প্রথম দিনে...",
                        "কে সে? কেন এসেছিল? উত্তর লুকিয়ে আছে প্রথম রাতে...",
                        "অথচ শুরুটা ছিল একেবারে সাধারণ একটা দিন... তারপর?"] if lang == "bn" else
                       ["लेकिन ये सब शुरू कैसे हुआ? लौटते हैं पहले दिन पर...",
                        "वो कौन थी? क्यों आई थी? जवाब छिपा है पहली रात में...",
                        "जबकि शुरुआत एक बिल्कुल आम दिन से हुई थी... फिर?"])
            tl = parts[1]["lines"][0]
            tl["text"] = f"{str(tl['text']).rstrip()} {random.choice(bridges)}"
            log(f"  tension bridge after the hook: {tl['text'][-60:]}")
    STORY_PART[0] = 2 if cold else 1
    end_lines = []
    choice = story.get("choice") if continues and isinstance(story.get("choice"), dict) else None
    vote_text = ""
    if not NO_BAIT and choice and choice.get("question") and choice.get("option1") and choice.get("option2"):
        vote_text = L["vote_line"].format(q=choice["question"], o1=choice["option1"], o2=choice["option2"])
    if story.get("ending_line"):                     # v102: never when the story already ends with these words
        tail_ = [x for sc in scenes[-2:] for ln in sc.get("lines") or [] for x in split_sentences(str(ln.get("text", "")))]
        if any(same_said(x, tail_s) for x in split_sentences(str(story["ending_line"])) for tail_s in tail_):
            log("  the last line is already in the story - not said again")
        else:
            end_lines.append({"speaker": "narrator", "text": story["ending_line"]})
    if vote_text:
        end_lines.append({"speaker": "narrator", "text": vote_text})
    if hidden and not NO_BAIT:
        end_lines.append({"speaker": "narrator", "text": L["find_ghost_line"]})
    lang_names = lambda ns: extras.name_list(ns, lang)
    if viewer and viewer.get("name"):
        end_lines.append({"speaker": "narrator", "text": L["viewer_credit"].format(name=viewer["name"])})
    vote_names = (prev or {}).get("vote", {}).get("names") if part >= 2 else None
    if vote_names:
        end_lines.append({"speaker": "narrator", "text": L["vote_thanks"].format(names=lang_names(vote_names))})
    if shout_names:
        end_lines.append({"speaker": "narrator", "text": L["shout_line"].format(names=lang_names(shout_names))})
    nxt = None if env("MODE") == "amavasya" else next_preview(story, history, lang, slot_hour, classic,
                                                                 cat=cat, continues=continues)
    last_img = shots_per_scene[-1][-1] if shots_per_scene[-1] else imgs[-1]
    first_end = end_lines[:1]                        # the story's last chilling line ...
    parts.append({"image": last_img, "lines": first_end or [{"speaker": "narrator", "text": "..."}],
                  "sounds": ["wind"], "mood": "creepy", "voices": voices})
    if nxt:                                          # ... then at once: what comes next, with its own card
        log("Next story preview:", nxt[:120])
        card = next_card(nxt, last_img)
        parts.append({"image": card or last_img, "lines": [{"speaker": "narrator", "emotion": "eerie", "text": nxt}],
                      "sounds": ["wind"], "mood": "creepy", "voices": voices})
    # A SHORT ENDING (YouTube: people leave when the story is over - a long goodbye lowers how much of the video
    # is watched): the 'how to join' talk is in the description and the first comment, not spoken any more
    asked = bool(nxt) and any(w in str(nxt) for w in ("ফলো", "फ़ॉलो", "फॉलो"))     # (never 'follow' twice in a row)
    if bye_:                                         # 30 Nov 2026: a goodbye of THIS story; 'follow' every 2nd video
        fl_ = FOLLOWS[lang][(len(history) // 2) % len(FOLLOWS[lang])].format(page=page)
        rest = end_lines[1:] + [{"speaker": "narrator", "text": bye_ if (asked or len(history) % 2) else f"{fl_} {bye_}"}]
    else:
        rest = end_lines[1:] + [{"speaker": "narrator", "text": (L["outro_short"] if asked else L["outro"]).format(page=page)}]
    parts.append({"image": last_img, "lines": rest, "sounds": ["wind"], "mood": "creepy", "voices": voices})

    try:
        no_line_twice(parts)
    except Exception as e:
        log("  repeat check of the whole video skipped:", str(e)[:100])
    STING_AT[0] = 1 if cold else 0      # the show's sound with the title, right after the hook
    MOOD_SEED[0] = sum(ord(ch) for ch in str(title)) % 997
    HOOK_TEXT[0] = str(story.get("thumbnail_text") or "").strip()
    video = os.path.join(WORK, "final.mp4")
    show_top = (series_label(special, L) if special == "karna" or special in NEW_SERIES else
                f"{SHOW_NAME[lang].get(slot_hour, SHOW_NAME[lang][EVENING])} · {HORROR_CATS[cat][lang]}")
    STATE["top_text"] = (show_top, re.sub(r"\s*\|.*$", "", title).strip())
    VOICE_CONTEXT[0] = "amavasya" if env("MODE") == "amavasya" else "main"
    try:
        build_video(parts, lang, video)
    except NoGoodVoice as e:
        log(f"Amavasya special skipped: no good voice left today for {e} (never the free voice in horror)")
        extras.telegram("🌑 আজ অমাবস্যার স্পেশাল বাদ গেল: Gemini-র আজকের গলা শেষ, আর ভূতের গল্প আমরা ফ্রি "
                        "গলায় দিই না। দুপুর ২টো আর রাত ৮টার গল্প আগের মতোই আসবে।")
        return
    log(f"Video ready: {duration(video):.0f} seconds")
    learn_length(duration(video))
    try:                                             # 24 Nov 2026: the narration against the reference style
        import voice_style as _VS2
        rep_ = _VS2.check_narration(list(NARR_WAVS), os.path.join(WORK, "narration_consistency_report.json"), log=log)
        if rep_:
            STATE["voice_style_check"] = {"matches": rep_["matches"], "of": len(rep_["comparison"]), "differs": rep_["differs"]}
    except Exception as e:
        log("  narration style check skipped:", str(e)[:120])
    cards_ = []                                      # pictures laid over the video (one re-encode for all)
    if special in NEW_SERIES and env("PREV_CARD") != "0":
        try:                                         # v82: 'আগের পর্বে: ...' over the first seconds (no voice)
            prev_ep = next((h for h in reversed(history) if h.get("special") == special and h.get("title")), None)
            if prev_ep:
                png_ = extras.prev_card_png(f"{series_label(special, L)} - আগের পর্বে" if lang == "bn" else
                                            f"{series_label(special, L)} - पिछले एपिसोड में",
                                            re.sub(r"^.*?:\s*", "", re.sub(r"\s*\|.*$", "", str(prev_ep["title"])))[:60],
                                            (W, H), os.path.join(WORK, "prev_card.png"), FONT)
                cards_.append((png_, 0.0, 5.0))
                log(f"  'last episode' card: {prev_ep['title'][:60]}")
        except Exception as e:
            log("  last-episode card skipped:", str(e)[:150])
    if lang == "bn" and env("LISTEN_BADGE") != "0" and (env("SPOTIFY_URL") or env("APPLE_PODCAST") != "0"):
        try:                                         # v101: 'also on Spotify / Apple Podcasts' at the start
            cards_.append((extras.listen_badge_png((W, H), os.path.join(WORK, "listen_badge.png"), FONT,
                                                   os.path.join(ASSETS, "badges"), lang), 6.0, 6.0))
        except Exception as e:
            log("  listen badge skipped:", str(e)[:100])
    try:                                             # v84: a small card for one of our features (every 2nd video)
        pc_ = promo_card_for(lang, duration(video))
        if pc_:
            cards_.append(pc_)
    except Exception as e:
        log("  feature card skipped:", str(e)[:150])
    if cards_:
        try:
            vw_ = os.path.join(WORK, "final_cards.mp4")
            extras.overlay_cards(video, cards_, vw_)
            os.replace(vw_, video)
        except Exception as e:
            log("  cards over the video skipped:", str(e)[:150])

    if STATE.get("binaural") and lang == "bn" and "🎧" not in title:     # v96: the headphone episode
        title = ("🎧 " + title)[:100]
        story["description"] = ("🎧 আজকের গল্পটা হেডফোনে শুনুন - শব্দ আসবে আপনার চারপাশ থেকে, পেছন থেকে, কানের পাশ থেকে।\n\n"
                                + str(story.get("description", "")))
    own = [t if t.startswith("#") else "#" + t.replace(" ", "") for t in story.get("hashtags", [])[:15]]
    seeds = ([HORROR_CATS[cat]["bn"], "ভূতের গল্প", "bhuter golpo"] if lang == "bn" else
             [HORROR_CATS[cat]["hi"], "bhoot ki kahani", "डरावनी कहानी"])
    trend_tags, seo_words = extras.seo_pack("horror", lang, os.path.join(HERE, "assets"), seeds) if not MOCK else ([], [])
    trend_tags, seo_words = horror_only(trend_tags), horror_only(seo_words)   # v86: no stray trending words
    tags = []                                        # Facebook shows the first 5: 2 of this story + 3 trending tags
    for t in own[:2] + trend_tags[:3] + L.get("core_tags", [])[:3] + own[2:] + trend_tags[3:]:
        if t.lower() not in {x.lower() for x in tags}:
            tags.append(t)
    prev_link = ""
    # never 'everything is fictional' under a 'based on true events' story - the two would contradict each other
    ai_note = (L.get("ai_true") or L["ai_note"]) if story.get("true_label") else L["ai_note"]
    if part >= 2:                                     # part 2: the link to part 1 right at the top
        p1 = next((h for h in reversed(history) if h.get("series_id") and h.get("series_id") == series_id
                   and int(h.get("part") or 0) == part - 1), None)
        if p1 and (p1.get("youtube") or p1.get("facebook")):
            lnk = (f"https://youtu.be/{p1['youtube']}" if p1.get("youtube")
                   else f"https://www.facebook.com/watch/?v={p1['facebook']}")
            prev_link = ("⏮️ আগের পর্ব আগে শুনে নিন: " if lang == "bn" else "⏮️ पिछला भाग पहले सुनिए: ") + lnk + "\n\n"
    diary_ = ""
    try:                                              # 30 Nov 2026: the storyteller's diary - one TRUE note
        diary_ = narrator_diary(story, cat, lang)
    except Exception as e:
        log("  storyteller's diary skipped:", str(e)[:100])
    story["description"] = (str(story.get("description", "")).strip() + ("\n\n" + diary_ if diary_ else ""))
    description = (f"{title}\n\n{prev_link}{story.get('description', '').strip()}\n\n" + (f"🗳️ {vote_text}\n\n" if vote_text else "")
                   + (f"{L['find_ghost']}\n\n" if hidden and not NO_BAIT else "") + f"{L['your_story']}\n\n{L['share_cta']}\n\n"
                   + f"{ai_note}\n\n{' '.join(tags)}")
    top_lines = uniq_top_lines(lang, used_names)     # v63: this week's district / the viewers in the story
    if top_lines:
        description = description.replace(f"{title}\n\n", f"{title}\n\n{top_lines}\n\n", 1)
    part_times, segs = TIMELINE
    labels = [sc.get("chapter") or f"{k + 1}" for k, sc in enumerate(scenes)]
    labels = (["⚡ " + ("ঝলক" if lang == "bn" else "झलक"), L["ch_intro"]] + labels) if STORY_PART[0] == 2 else \
        ([labels[0], L["ch_intro"]] + labels[1:]) if cold else [L["ch_intro"]] + labels
    chap = extras.chapters_text(part_times, labels + [L["ch_end"]], L["chapters"])
    try:                                             # v68: where each chapter starts (to learn where viewers leave)
        STATE["timeline"] = {"len": round(duration(video)),
                             "parts": [[round(t_), str(l_)[:40]] for t_, l_ in zip(part_times, labels)]}
    except Exception:
        pass
    yt_description = description.replace(f"\n\n{ai_note}", (f"\n\n{chap}" if chap else "") + f"\n\n{ai_note}")
    # YouTube: the first lines are what search shows - a 2-3 sentence summary and the words people search for
    yt_description = extras.search_head("horror", lang, story.get("description", ""), seo_words[:4]) + "\n\n" + \
        yt_description.replace(f"\n\n{story.get('description', '').strip()}\n\n", "\n\n", 1)
    try:                                             # v63: district wish, 'your name in a story', the ghost map
        yt_more = "\n\n".join(uniq_invites(lang, youtube=True))
        if yt_more:
            yt_description = yt_description.replace(f"\n\n{ai_note}", f"\n\n{yt_more}\n\n{ai_note}", 1)
    except Exception as e:
        log("  YouTube invitations skipped:", str(e)[:100])
    try:                                             # v76: read the story, send your own experience, fan channel
        g_links = growth_links(lang)
        if g_links:
            yt_description = yt_description.replace(f"\n\n{ai_note}", f"\n\n{g_links}\n\n{ai_note}", 1)
    except Exception as e:
        log("  growth links skipped:", str(e)[:100])
    yt_title = title
    kw = next((w for w in seo_words if w.lower() not in title.lower() and len(title) + 3 + len(w) <= 100), "")
    if kw:
        yt_title = f"{title} | {kw}"
    try:                                             # v111: THIS story's own search words (places, Bengali + English)
        sw_ = story_search_words(story, title, lang)
        yt_tags = list(dict.fromkeys(sw_.get("en", [])[:8] + sw_.get("bn", [])[:6] + list(seo_words) + tags))
        if sw_.get("en") or sw_.get("bn"):
            yt_description = yt_description.replace(
                f"\n\n{ai_note}", "\n\n🔎 " + ", ".join((sw_.get("bn", [])[:6] + sw_.get("en", [])[:8])) + f"\n\n{ai_note}", 1)
    except Exception as e:
        log("  story search words skipped:", str(e)[:100])
        yt_tags = [w for w in seo_words] + tags
    try:                                             # v77: the safety check before every upload
        yt_title, yt_description, yt_tags, n1 = extras.safety_check(yt_title, yt_description, yt_tags, "horror")
        title, description, _t, n2 = extras.safety_check(title, description, [], "horror")
        extras.thumb_safe(thumb)
        if n1 or n2:
            log("  safety check: " + "; ".join(dict.fromkeys(n1 + n2)))
            extras.note("নিরাপত্তা-পরীক্ষা: " + "; ".join(dict.fromkeys(n1 + n2))[:300])
    except Exception as e:
        log("  safety check skipped:", str(e)[:120])

    gate_, integ_ = {"passed": True, "problems": [], "note": "not checked"}, None
    try:                                             # 24 Nov 2026: the QUALITY GATE before anything is posted
        import episode_ledger as _EL
        integ_ = _EL.integrity(story, list(TIMELINE[1]) if len(TIMELINE) > 1 else [])
        log(f"  story ledger: {integ_['in_video']}/{integ_['sentences']} sentences in the video, "
            f"{len(integ_['missing'])} missing, {len(integ_['said_twice'])} twice, ending "
            + ("present" if integ_["ending_present"] else "MISSING"))
        fw_ = os.path.join(WORK, "full.wav")
        ok_, gate_ = _EL.quality_gate(video, duration(fw_) if os.path.exists(fw_) else None, (W, H), log=log)
    except Exception as e:
        log("  quality gate could not run:", str(e)[:150])
        ok_ = True
    if not ok_ and env("QC_GATE") != "0":
        msg_ = "; ".join(gate_.get("problems", []))[:300]
        log("QUALITY GATE FAILED - the video is NOT posted:", msg_)
        if not (MOCK or DRY_RUN):
            _tg_text(f"⛔ ভিডিওটা পোস্ট করা হয়নি - শেষ পরীক্ষায় সমস্যা: {msg_}\nভিডিওটা run-এর artifact-এ ৩ দিন থাকবে।")
        try:
            _EL.write_package(WORK, SLOT, story, parts, list(TIMELINE[1]), title, description, tags, thumb, {}, gate_,
                              integ_, STATE, log=log)
        except Exception:
            pass
        with open(os.path.join(HERE, "fail_reason.txt"), "w", encoding="utf-8") as f_:
            f_.write("শেষ মান-পরীক্ষায় ভিডিও আটকেছে: " + msg_)
        raise SystemExit("quality gate failed - not posted")
    if integ_ and not integ_["ending_present"] and not MOCK:
        extras.note("গল্পের শেষ অংশ ভিডিওতে পাওয়া যায়নি - production_report দেখুন")

    results = {}
    if DRY_RUN:
        log("DRY RUN - not posting. Files are in the 'work' folder.")
    else:
        try:
            if dest_on("facebook"):
                results["facebook"] = post_to_facebook(video, thumb, title, description)
                log("Posted to Facebook:", results["facebook"])
            else:
                log("Facebook switched off on Telegram - not posted there")
        except Exception as e:
            log("FACEBOOK FAILED:", e)
            results["facebook_error"] = str(e)[:200]
        if youtube_ready():
            try:
                loc = extras.yt_localizations(yt_title, yt_description, lang, env("GEMINI_API_KEY"))
                results["youtube"] = post_to_youtube(video, thumb, yt_title, yt_description, yt_tags, lang, loc)
                log("Posted to YouTube:", results["youtube"])
            except Exception as e:
                log("YOUTUBE FAILED:", e)
                results["youtube_error"] = str(e)[:200]
        else:
            log("YouTube secrets not set - skipping YouTube")
        extras.alert_post_errors(results, "ভূতের bot", title)
        if not results.get("facebook") and not results.get("youtube") and (dest_on("facebook") or dest_on("youtube")):
            raise SystemExit("Posting failed everywhere - see messages above.")
        if results.get("youtube"):                   # the second thumbnail, kept for the weak-video test
            try:
                tb = os.path.join(WORK, "thumbnail_b.jpg")
                if os.path.exists(tb):
                    extras.keep_thumb_b(THUMB_B, results["youtube"], tb)
            except Exception as e:
                log("  second thumbnail not kept:", str(e)[:100])

    try:                                             # 24 Nov 2026: the episode's delivery package
        import episode_ledger as _EL2
        _EL2.write_package(WORK, SLOT, story, parts, list(TIMELINE[1]) if len(TIMELINE) > 1 else [], title, description,
                           tags, thumb, results, gate_, integ_, STATE, log=log)
        if results.get("facebook") or results.get("youtube"):
            links_ = [f"Facebook: https://www.facebook.com/watch/?v={results['facebook']}" if results.get("facebook") else "",
                      f"YouTube: https://youtu.be/{results['youtube']}" if results.get("youtube") else ""]
            vs_ = STATE.get("voice_style_check") or {}
            extras.note("✅ মান-পরীক্ষা পাস, প্রকাশিত। " + " | ".join(x for x in links_ if x)
                        + (f" | গল্পের {integ_['in_video']}/{integ_['sentences']} বাক্য ভিডিওতে" if integ_ else "")
                        + (f" | বলার ধরন রেফারেন্সের সঙ্গে {vs_.get('matches')}/{vs_.get('of')} মিলেছে" if vs_ else ""))
    except Exception as e:
        log("  episode package skipped:", str(e)[:150])
    STATE["adda_q"] = str(story.get("comment_question", "")).strip()
    first = [vote_text or str(story.get("comment_question", "")).strip()]
    if hidden and not NO_BAIT:
        first.append(L["find_ghost"])
    if viewer and viewer.get("name"):
        first.append(L["credit_comment"].format(name=viewer["name"]))
    if vote_names:
        first.append(L["vote_comment"].format(names=extras.name_list(vote_names, lang, 10)))
    if shout_names:
        first.append(L["shout_comment"].format(names=extras.name_list(shout_names, lang, 10)))
    if not NO_BAIT:
        first.append(L["join_comment"])
    if lang == "bn" and env("TG_CHANNEL_COMMENT") != "0":   # v89: the fan channel in every first comment
        first.append(f"📢 নতুন গল্পের খবর সবার আগে পেতে আমাদের Telegram চ্যানেলে যোগ দিন: {channel_link()}"
                     + (f"\n💬 গল্প নিয়ে রাতের আড্ডা: {adda_link()}" if adda_link() else ""))
    try:
        first += uniq_invites(lang)                  # v63: which district next Tuesday? + the ghost map
    except Exception as e:
        log("  first-comment invitations skipped:", str(e)[:100])
    story["comment_question"] = "\n\n".join(x for x in first if x)
    results.update(grow(video, story, title, lang, L, tags, results, history, page))

    history.append({"date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "lang": lang, "slot": SLOT,
                    "pending_comments": list(extras.PENDING),
                    "source": STATE.get("source_name") or (prev or {}).get("source") or None,
                    "idea_used": STATE.get("idea_used"),
                    "trend_used": STATE.get("trend_used"),
                    "len_arm": STATE.get("len_arm"), "listener_score": STATE.get("listener_score"),
                    "fresh": STATE.get("fresh"),
                    "style_pick": STATE.get("style_pick"),
                    "discovery_id": (STATE.get("discovery") or {}).get("id"),
                    "story_class": STATE.get("story_class"),
                    "true_sources": STATE.get("true_sources") or None,
                    "crossover": STATE.get("crossover") or None,
                    "opening": STATE.get("opening"),
                    "category": STATE.get("category"),
                    "question_post": extras.fb_question_post(
                        history, "horror", lang, photo=(HIDDEN_PICS[0] if HIDDEN_PICS else None),
                        link=(f"https://www.facebook.com/watch/?v={results['facebook']}" if results.get("facebook") else "")
                    ) if not (MOCK or DRY_RUN) and env("QUESTION_POST") == "1" else None,
                    "title_b": (str(story.get("title_b") or "").strip()[:85] + (f" | {L['part'].format(n=part)}" if part else "")) or None,
                    "theme": theme, "format": fmt, "part": part, "continues": continues, "series_id": series_id, "title": title, "festival": festival,
                    "summary": str(story.get("summary") or story.get("description") or "")[:500] or None,
                    "sequel_of": STATE.get("sequel_of"), "best_comment_id": STATE.get("best_comment_id"),
                    "special": special, "viewer_story_id": viewer["id"] if viewer else None,
                    "classic_id": classic[0] if special == "classic" and classic else None,
                    "episode_summary": str(story.get("episode_summary", ""))[:400] if special == "karna" else None,
                    "karna_origin": True if special == "karna" else None,
                    "hidden": hidden, "mystery_answer": int(str(story.get("mystery_answer", 0) or 0)[:1] or 0)
                    if str(story.get("mystery_answer", 0) or 0)[:1].isdigit() else 0, **results})
    try:                                             # v63: district of the week, viewers' names, the ghost map pin
        rec = history[-1]
        for k_ in ("thumb_src", "timeline", "hook_style"):   # v68: whose thumbnail; where each chapter starts
            if STATE.get(k_):
                rec[k_] = STATE[k_]
        if STATE.get("district"):
            rec["district_week"] = STATE["district"]
        if special in SERIES_BIBLE and story.get("tagline"):
            rec["tagline"] = str(story["tagline"])[:160]      # (shown in the case files on the website)
        if used_names:
            rec["viewer_names"] = [p[0] for p in used_names]
        dk = map_add(story, title, results, lang, HORROR_CATS.get(cat, {}).get("bn", ""))
        if dk:
            rec["district"] = dk
        thank_named_viewers(used_names, results, lang)
    except Exception as e:
        log("  ghost map / district note skipped:", str(e)[:150])
    STATE["posted_now"] = True
    if not MOCK and not DRY_RUN:
        save_promise(story, slot_hour, lang, continues)
        try:                                         # v81: its storyteller's sentences are never used again
            remember_said(story)
            push_now([SAID_FILE], "sentences remembered")
        except Exception as e:
            log("  sentences not remembered:", str(e)[:100])
    if not MOCK:
        save_history(history)
        try:                                         # V8: what went where - for /retry_publish and the report
            publish_state_save(SLOT, history[-1], yt_title, yt_description, yt_tags, description, lang)
        except Exception as e:
            log("  publish state not saved:", str(e)[:100])
        cat_ = STATE.get("category", "gram")
        if continues:                                # the next part comes on this category's next day
            last_sc = story["scenes"][-1] if story.get("scenes") else {}
            extras.series_put(NEXT_PART, cat_, {
                "created": (prev or {}).get("created") or dt.datetime.now(dt.timezone.utc).isoformat(),
                "category": cat_, "lang": lang, "theme": theme, "fmt": fmt, "special": special,
                "title": (prev or {}).get("title") or re.sub(r"\s*\|.*$", "", title).strip(),
                "done": part, "total": total, "series_id": series_id, "case_no": STATE.get("case_no"),
                "summary": (((prev or {}).get("summary") or "") + f"\nPart {part}: " + str(story.get("summary", "")))[-4000:],
                "last_lines": " / ".join(str(ln.get("text", "")) for ln in (last_sc.get("lines") or [])[-4:]),
                "outline": STATE.get("outline") or (prev or {}).get("outline", ""),
                "characters": story.get("characters"), "setting": story.get("setting", ""),
                "arc": STATE.get("arc") or (prev or {}).get("arc"),
                "crossover": STATE.get("crossover") or (prev or {}).get("crossover"),
                "source": STATE.get("source_name", "") or (prev or {}).get("source", "")})
            log(f"Series: part {part + 1} of {total} comes on this category's next day")
        elif part >= 2:
            extras.series_put(NEXT_PART, cat_, None)
        if not continues and special in SERIES_BIBLE:   # the case is over: into the series' memory
            try:
                bible_add(special, title, story.get("episode_summary") or str(story.get("summary", ""))[:300])
            except Exception as e:
                log("  series memory skipped:", str(e)[:100])
        if special in SERIES_BIBLE:                  # v70: the series' case files on the website
            try:
                if cases_page(history):
                    push_now([MAP_DIR], "case files")
            except Exception as e:
                log("  case files skipped:", str(e)[:120])
    if viewer and not DRY_RUN:                       # tell the viewer their story is out
        try:
            if viewer["id"].startswith("fb_") and results.get("facebook"):
                extras.fb_comment(viewer["id"][3:], L["reply_viewer"] + f" https://www.facebook.com/{results['facebook']}")
        except Exception as e:
            log("  reply to viewer skipped:", str(e)[:120])
    if shout_ids and results.get("facebook") and not DRY_RUN:
        n = extras.reply_to(shout_ids, L["congrats_reply"].format(link=f"https://www.facebook.com/{results['facebook']}"))
        log(f"  congratulated {n} viewers under their comments")
    if not MOCK and not DRY_RUN:
        try:                                         # v76: countdown story, fan channel, written story, web page ...
            growth_after_post(story, title, results, history, lang, video, thumb, slot_hour, special, viewer)
        except Exception as e:
            log("  growth steps skipped:", str(e)[:200])
    page_name = env(f"PAGE_NAME_{lang.upper()}") or "Daily Horror Story"
    try:                                             # V8: the subject's class + sources, destinations, cost
        import discovery
        import zerocost
        v8_ = [f"🏷️ {discovery.KIND_BN.get(STATE.get('story_class') or ('true' if STATE.get('creator_true') else 'fiction'), '')}"]
        if (STATE.get("discovery") or {}).get("report_bn"):
            v8_.append("🧭 " + STATE["discovery"]["report_bn"])
        v8_ += [f"📰 সূত্র: {s_.get('url')}" for s_ in (STATE.get("true_sources") or [])[:3]]
        v8_.append("🎧 Podcast RSS: " + ("পর্ব যোগ হয়েছে (Spotify/Apple নিজেরা পড়ে নেবে - /podcast_status-এ যাচাই)"
                                        if dest_on("podcast") else "বন্ধ (/podcast_on)"))
        v8_.append(zerocost.summary_bn())
    except Exception:
        v8_ = []
    extras.telegram(extras.report_text(page_name, title, results, history) + ("\n" + "\n".join(v8_) if v8_ else ""))
    # v110: the day's stories are written by their OWN run at 2 AM (mode=write); writing them after the 8 PM video
    # only when switched on (NIGHT_WRITE = 1)
    if slot_hour == EVENING and env("NIGHT_WRITE") == "1" and env("MODE") not in ("amavasya", "compilation") and SLOT and \
            str(SLOT).startswith(dt.datetime.now(extras.IST).date().isoformat()):
        try:                                         # v68: tomorrow's two stories now + their titles to you by 9 PM
            write_tomorrow(history)
        except Exception as e:
            log("  tomorrow's stories not written tonight (the morning run will):", str(e)[:200])


def REUSE_FB():
    """v112 (Facebook refuses monetisation for 'reused / repurposed' content): the videos made from our OWN earlier
    videos - Sunday compilation, district compilation, a series joined into one, old-video Reels, the night
    sounds - go only to YouTube; on Facebook only when switched on (REUSED_ON_FB = 1)"""
    return env("REUSED_ON_FB") == "1"


def make_series_full(history):
    """Sunday: every big story finished this week (all its parts) as ONE full video - 'সম্পূর্ণ গল্প'."""
    global FONT
    now = dt.datetime.now(dt.timezone.utc)
    groups = {}
    for h in history[-60:]:
        if not h.get("part") or not h.get("facebook") or h.get("kind"):
            continue
        try:
            t = dt.datetime.fromisoformat(str(h.get("date")))
        except Exception:
            continue
        if (now - t.replace(tzinfo=t.tzinfo or dt.timezone.utc)).days > 8:
            continue
        key = h.get("series_id") or f"{h.get('lang')}|{h.get('theme')}"
        groups.setdefault(key, {})[int(h["part"])] = h
    done = {h.get("series_key") for h in history if h.get("kind") == "series_full"}
    for key, parts in groups.items():
        last = parts[max(parts)]
        finished = max(parts) >= 2 and not last.get("continues", False)
        if key in done or not finished or sorted(parts) != list(range(1, max(parts) + 1)):
            continue
        lang = parts[1].get("lang", "bn")
        L = LANGS[lang]
        FONT = find_font(lang)
        base_title = str(parts[1].get("title", "")).split(" | ")[0].strip()
        full = "সম্পূর্ণ গল্প" if lang == "bn" else "पूरी कहानी"
        log(f"Full story of the series: {base_title} ({len(parts)} parts)")
        try:
            clips, chapters, t = [], [], 0.0
            for n in sorted(parts):
                src, _ = extras.fb_video_source(parts[n]["facebook"])
                if not src:
                    raise RuntimeError(f"no video link for part {n}")
                raw = extras.download(src, os.path.join(WORK, f"sraw_{n}.mp4"))
                c = extras.normalize_clip(raw, os.path.join(WORK, f"s_{n:02d}.mp4"))
                os.remove(raw)
                chapters.append((t, L["part"].format(n=n)))
                t += duration(c)
                clips.append(c)
            lst = os.path.join(WORK, "series.txt")
            with open(lst, "w") as f:
                f.writelines(f"file '{os.path.basename(c)}'\n" for c in clips)
            video = os.path.join(WORK, "series_full.mp4")
            run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", video])
            fr = os.path.join(WORK, "series_frame.jpg")
            run(["ffmpeg", "-y", "-ss", f"{min(60, t / 4):.1f}", "-i", video, "-frames:v", "1", fr])
            thumb = os.path.join(WORK, "series_thumb.jpg")
            try:
                extras.poster_thumbnail(fr, full, base_title[:40], thumb, "horror", FONT)
            except Exception:
                make_thumbnail(fr, full, thumb, L["label"])
            title = f"{base_title} | {full} ({len(parts)} {'পর্ব একসাথে' if lang == 'bn' else 'भाग एक साथ'})"[:95]
            chap = L["chapters"] + "\n" + "\n".join(f"{extras.fmt_time(s)} {n}" for s, n in chapters)
            tags = ["#HorrorStory", "#BhooterGolpo", "#FullStory", "#BanglaHorror"]
            description = f"{title}\n\n{chap}\n\n{L['ai_note']}\n\n{' '.join(tags)}"
            results = {}
            if not DRY_RUN:
                try:
                    results["facebook"] = post_to_facebook(video, thumb, title, description) if REUSE_FB() else None
                    log("Posted full story to Facebook:", results["facebook"])
                except Exception as e:
                    log("FACEBOOK FAILED:", e)
                if youtube_ready() and extras.yt_extra_ok():
                    try:
                        results["youtube"] = post_to_youtube(video, thumb, title, description, tags, lang)
                        log("Posted full story to YouTube:", results["youtube"])
                        extras.yt_add_to_playlist(results["youtube"], L["playlist"], lang)
                    except Exception as e:
                        log("YouTube full story skipped:", str(e)[:200])
                history.append({"date": now.isoformat(timespec="minutes"), "lang": lang, "kind": "series_full",
                                "series_key": key, "title": title, **results})
                save_history(history)
            for c in clips + [video]:
                if os.path.exists(c):
                    os.remove(c)
        except Exception as e:
            log("  full story skipped:", str(e)[:200])


# ===================================================================================================== v101
def wiki_page(history):
    """docs/wiki.html - 'ভূতের বিশ্বকোষ': every series with its people and all its episodes in order, and every
    district with its stories, listeners' legends and haunted places. Rebuilt after each story."""
    import html
    if MOCK or env("WIKI") == "0":
        return False
    e = lambda s: html.escape(str(s or ""))
    def links_of(h):
        o = ""
        if h.get("youtube"):
            o += f'<a href="https://youtu.be/{e(h["youtube"])}">▶ YouTube</a> '
        if h.get("facebook"):
            o += f'<a href="https://www.facebook.com/{e(h["facebook"])}">▶ Facebook</a>'
        return o
    eps = lambda sp: [h for h in history if h.get("special") == sp and not h.get("kind") and (h.get("youtube") or h.get("facebook"))]
    nav, body = [], ""
    series = [(sp, head, about, []) for sp, head, about in CASE_SERIES] + \
             [(k, f"{v.get('icon', '')} {v['bn']}", v.get("about", ""), v.get("cast") or []) for k, v in NEW_SERIES.items()]
    for sp, head, about, cast in series:
        rows = eps(sp)
        if not rows and not cast:
            continue
        nav.append(f'<a href="#{e(sp)}">{e(head)}</a>')
        people = "".join(f"<li><b>{e(c.get('name_local') or c.get('name'))}</b></li>" for c in cast)
        lst = "".join(f"<li>{e(re.sub(r'[|].*$', '', str(h.get('title', ''))).strip())} <small>{e(str(h.get('date', ''))[:10])}"
                      f"</small><br>{links_of(h)}</li>" for h in rows)
        body += (f'<section id="{e(sp)}"><h2>{e(head)}</h2><p class="a">{e(about)}</p>'
                 + (f"<h3>চরিত্র</h3><ul>{people}</ul>" if people else "")
                 + f"<h3>সব পর্ব ({len(rows)})</h3><ol>{lst or '<li>প্রথম পর্ব আসছে</li>'}</ol></section>")
    items = _jload(MAP_JSON, [])
    by_d = {}
    for x in items if isinstance(items, list) else []:
        by_d.setdefault(x.get("dn") or "", []).append(x)
    dsec = ""
    for dn, xs in sorted(by_d.items(), key=lambda kv: -len(kv[1])):
        if not dn:
            continue
        li = ""
        for x in xs:
            kind_ = "🗺️ শ্রোতার লোককথা" if x.get("folk") else ("📍 ভূতুড়ে জায়গা" if x.get("cat") == "ভূতুড়ে জায়গা" else "👻 গল্প")
            lk = (f'<a href="{e(x["yt"])}">▶ YouTube</a> ' if x.get("yt") else "") + (f'<a href="{e(x["fb"])}">▶ Facebook</a>' if x.get("fb") else "")
            li += f"<li>{kind_}: {e(x.get('t'))}" + (f"<br><small>{e(x.get('s'))}</small>" if x.get("s") else "") + f"<br>{lk}</li>"
        dsec += f"<details><summary>{e(dn)} ({len(xs)})</summary><ul>{li}</ul></details>"
    page = ("<!doctype html><html lang='bn'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,"
            "initial-scale=1'><title>ভূতের বিশ্বকোষ - Daily Horror Story</title><meta name='description' content='বাংলা "
            "ভূতের গল্পের সব সিরিজ, চরিত্র, পর্ব আর জেলা ধরে ধরে গল্প।'><style>body{margin:0;background:#0b0b10;color:#f2efe9;"
            "font-family:'Noto Sans Bengali',system-ui,sans-serif}main{max-width:860px;margin:0 auto;padding:16px}"
            "h1{color:#ffcf4a}h2{color:#ffcf4a;border-bottom:1px solid #333;padding-bottom:6px}a{color:#ffd9d9}.a{color:#a9a3b5}"
            "li{margin:8px 0}nav a{display:inline-block;margin:4px 8px 4px 0;background:#16161f;padding:6px 10px;"
            "border-radius:8px;text-decoration:none}details{background:#16161f;margin:8px 0;padding:10px;border-radius:10px}"
            "summary{cursor:pointer;font-weight:700}</style></head><body><main><h1>📚 ভূতের বিশ্বকোষ</h1>"
            "<p class='a'>আমাদের সব সিরিজ, তাদের চরিত্র আর সব পর্ব - আর বাংলার প্রতিটা জেলার গল্প, শ্রোতাদের লোককথা ও "
            f"ভূতুড়ে জায়গা।</p><nav>{''.join(nav)}<a href='#district'>🗺️ জেলা ধরে</a></nav>{body}"
            f"<section id='district'><h2>🗺️ জেলা ধরে</h2>{dsec}</section><p><a href='./'>← ভূতের মানচিত্র</a> · "
            "<a href='cases.html'>📁 কেস ফাইল</a> · <a href='golpo/'>📖 সব গল্প</a></p></main></body></html>")
    os.makedirs(MAP_DIR, exist_ok=True)
    pth = os.path.join(MAP_DIR, "wiki.html")
    old = open(pth, encoding="utf-8").read() if os.path.exists(pth) else ""
    if old == page:
        return False
    with open(pth, "w", encoding="utf-8") as f:
        f.write(page)
    return True


REQ_FILE = os.path.join(ASSETS, "requests.json")


def request_mining(history):
    """once a week: what viewers ASKED FOR on their own in the comments ('শ্মশান নিয়ে গল্প বলুন') -> a list of
    topics with how many asked; the 8 PM story takes the most-asked one (and says so)"""
    if MOCK or env("VIEWER_REQUESTS") == "0":
        return False
    rq = _jload(REQ_FILE, {}) or {}
    wk = f"{dt.datetime.now(extras.IST).isocalendar()[0]}-W{dt.datetime.now(extras.IST).isocalendar()[1]:02d}"
    if rq.get("week") == wk:
        return False
    texts = []
    for h in [h for h in history if not h.get("kind") and (h.get("facebook") or h.get("youtube"))][-14:]:
        try:
            texts += [c for c in extras.comment_texts(h.get("facebook"), h.get("youtube")) if 6 <= len(c) <= 300][:40]
        except Exception:
            pass
    rq["week"] = wk
    if len(texts) < 5:
        _jsave(REQ_FILE, rq)
        return False
    got = _gem_json("These are viewers' comments under our Bengali horror stories. Find ONLY the story topics that "
                    "viewers explicitly ASKED us to make (e.g. 'please tell a story about a cremation ground'), merge "
                    "the same wishes, count how many different comments asked for each. Ignore praise, questions and "
                    "anything else. Answer ONLY JSON: [{\"topic_en\": \"short English topic\", \"topic_bn\": \"the same "
                    "in simple Bengali (3-8 words)\", \"count\": n}] ([] if nobody asked)\n" +
                    "\n".join(f"- {x[:300]}" for x in texts[:300]))
    old = {str(x.get("topic_en", "")).lower(): x for x in rq.get("items") or []}
    for x in got if isinstance(got, list) else []:
        k = str(x.get("topic_en", "")).strip().lower()
        if not k:
            continue
        if k in old:
            old[k]["count"] = int(old[k].get("count", 0)) + int(x.get("count") or 1)
        else:
            old[k] = {"topic_en": x.get("topic_en"), "topic_bn": x.get("topic_bn"), "count": int(x.get("count") or 1)}
    rq["items"] = sorted(old.values(), key=lambda x: -int(x.get("count") or 0))[:40]
    _jsave(REQ_FILE, rq)
    try:
        push_now([REQ_FILE], "viewers' story requests")
    except Exception:
        pass
    log(f"  viewers' requests this week: {len(got) if isinstance(got, list) else 0} topic(s)")
    return True


def request_for_story():
    rq = _jload(REQ_FILE, {}) or {}
    for x in rq.get("items") or []:
        if not x.get("used") and int(x.get("count") or 0) >= int(env("REQUEST_MIN") or 2):
            x["used"] = dt.datetime.now(extras.IST).date().isoformat()
            _jsave(REQ_FILE, rq)
            try:
                push_now([REQ_FILE], "a viewers' request becomes a story")
            except Exception:
                pass
            return x
    return None


DFULL_FILE = os.path.join(ASSETS, "district_full.json")


def district_full(history, L, lang="bn"):
    """second Sunday of the month: ONE district's stories joined into one long video ('পুরুলিয়ার ভূতের গল্প') -
    people search their own district's name. No new voice."""
    if MOCK or DRY_RUN or env("DISTRICT_FULL") == "0":
        return False
    done = _jload(DFULL_FILE, {}) or {}
    month = dt.datetime.now(extras.IST).strftime("%Y-%m")
    if done.get("month") == month:
        return False
    items = _jload(MAP_JSON, [])
    by_d = {}
    for x in items if isinstance(items, list) else []:
        if x.get("fb") and not x.get("folk") and x.get("cat") != "ভূতুড়ে জায়গা" and x.get("d") in DISTRICT:
            by_d.setdefault(x["d"], []).append(x)
    used = set(done.get("used") or [])
    cands = sorted(((len(v), k) for k, v in by_d.items() if len(v) >= 3 and k not in used), reverse=True)
    if not cands:
        return False
    key = cands[0][1]
    dn = DISTRICT[key][1]
    clips, chapters, t_ = [], [], 0.0
    for x in by_d[key][:6]:
        if t_ > 75 * 60:
            break
        try:
            vid = re.sub(r".*[=/]", "", x["fb"])
            src, _ = extras.fb_video_source(vid)
            if not src:
                continue
            raw = extras.download(src, os.path.join(WORK, f"draw_{len(clips)}.mp4"))
            c = extras.normalize_clip(raw, os.path.join(WORK, f"d_{len(clips):02d}.mp4"))
            os.remove(raw)
            chapters.append((t_, x.get("t", "")))
            t_ += duration(c)
            clips.append(c)
        except Exception as e:
            log("  one district story skipped:", str(e)[:100])
    if len(clips) < 2:
        return False
    lst = os.path.join(WORK, "district.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(c)}'\n" for c in clips)
    video = os.path.join(WORK, "district_full.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", video])
    fr = os.path.join(WORK, "district_frame.jpg")
    run(["ffmpeg", "-y", "-ss", f"{min(60, t_ / 4):.1f}", "-i", video, "-frames:v", "1", fr])
    thumb = os.path.join(WORK, "district_thumb.jpg")
    try:
        extras.poster_thumbnail(fr, f"{dn}-এর ভূত", f"{len(clips)}টা গল্প একটানা", thumb, "horror", FONT)
    except Exception:
        make_thumbnail(fr, f"{dn}-এর ভূতের গল্প", thumb, L["label"])
    title = f"{dn}-এর ভূতের গল্প | {len(clips)}টা গল্প একটানা | Bengali Horror Stories"[:95]
    chap = L["chapters"] + "\n" + "\n".join(f"{extras.fmt_time(s)} {n_}" for s, n_ in chapters)
    tags = ["#ভূতেরগল্প", f"#{dn.replace(' ', '')}", "#BhuterGolpo", "#BengaliHorrorStory"]
    description = f"{title}\n\n{dn} জেলার লোককথা আর ভূতের গল্প এক জায়গায়।\n\n{chap}\n\n{L['ai_note']}\n\n{' '.join(tags)}"
    res = {}
    try:
        res["facebook"] = post_to_facebook(video, thumb, title, description) if REUSE_FB() else None
    except Exception as e:
        log("  district video (Facebook) skipped:", str(e)[:150])
    if youtube_ready() and extras.yt_extra_ok():
        try:
            res["youtube"] = post_to_youtube(video, thumb, title, description, tags, lang)
        except Exception as e:
            log("  district video (YouTube) skipped:", str(e)[:150])
    if res:
        history.append({"date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "lang": lang,
                        "kind": "district_full", "title": title, **res})
        save_history(history)
    _jsave(DFULL_FILE, {"month": month, "used": sorted(used | {key})})
    push_now([DFULL_FILE], "district video")
    for c in clips + [video]:
        if os.path.exists(c):
            os.remove(c)
    log(f"District video: {title}")
    return bool(res)


def make_compilation(history):
    """Sunday special: this week's stories (one language) joined into one long video with chapters.
    First, every big story finished this week is posted as one full video."""
    global FONT
    try:
        make_series_full(history)
    except Exception as e:
        log("  full stories skipped:", str(e)[:200])
    if 8 <= dt.datetime.now(extras.IST).day <= 14:     # v101: second Sunday - one district's stories in one video
        try:
            district_full(history, LANGS["bn"], "bn")
        except Exception as e:
            log("  district video skipped:", str(e)[:150])
    if env("MARATHON") != "0" and dt.datetime.now(extras.IST).day <= 7:   # v63: first Sunday of the month
        try:
            if make_marathon(history):
                return
        except Exception as e:
            log("  night marathon skipped - the weekly compilation instead:", str(e)[:200])
        for f in os.listdir(WORK):                   # (room for the weekly compilation)
            if f.startswith(("mraw_", "m_", "marathon")) and f.endswith(".mp4"):
                os.remove(os.path.join(WORK, f))
    now = dt.datetime.now(dt.timezone.utc)
    week = []
    for h in history[-40:]:
        try:
            t = dt.datetime.fromisoformat(str(h.get("date")))
        except Exception:
            continue
        if (now - t.replace(tzinfo=t.tzinfo or dt.timezone.utc)).days <= 7 and h.get("facebook") \
                and not h.get("kind"):
            week.append(h)
    langs = [h.get("lang") for h in week]
    lang = env("LANGUAGE") if env("LANGUAGE") in LANGS else (max(set(langs), key=langs.count) if langs else "bn")
    items = [h for h in week if h.get("lang") == lang][-12:]
    if len(items) < 3:
        log(f"Weekly compilation: only {len(items)} stories this week - skipped")
        return
    L = LANGS[lang]
    FONT = find_font(lang)
    clips, chapters, frames, t = [], [], [], 0.0
    for k, h in enumerate(items):
        try:
            src, _ = extras.fb_video_source(h["facebook"])
            if not src:
                raise RuntimeError("no video link")
            raw = extras.download(src, os.path.join(WORK, f"raw_{k}.mp4"))
            c = extras.normalize_clip(raw, os.path.join(WORK, f"c_{k:02d}.mp4"))
            os.remove(raw)
            d = duration(c)
            fr = os.path.join(WORK, f"fr_{k}.jpg")
            run(["ffmpeg", "-y", "-ss", f"{min(40, d / 3):.1f}", "-i", c, "-frames:v", "1", fr])
            frames.append(fr)
            chapters.append((t, h.get("title", f"{k + 1}")))
            clips.append(c)
            t += d
            log(f"  added: {h.get('title', '')[:50]} ({d / 60:.1f} min)")
        except Exception as e:
            log(f"  skipped one story: {str(e)[:150]}")
    if len(clips) < 3:
        log("Weekly compilation: not enough videos could be downloaded - skipped")
        return
    lst = os.path.join(WORK, "comp.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(c)}'\n" for c in clips)
    video = os.path.join(WORK, "final.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", video])
    minutes = int(round(t / 60))
    title = L["comp_title"].format(m=minutes, n=len(clips))[:95]
    base = extras.collage(frames, os.path.join(WORK, "thumb_base.jpg"))
    thumb = os.path.join(WORK, "thumbnail.jpg")
    make_thumbnail(base, L["comp_thumb"].format(m=minutes), thumb, L["label"])
    chap = L["chapters"] + "\n" + "\n".join(f"{extras.fmt_time(s)} {n[:60]}" for s, n in chapters)
    tags = ["#HorrorStories", "#BhootKiKahani", "#BhooterGolpo", "#HorrorCompilation"]
    description = f"{title}\n\n{chap}\n\n{L['ai_note']}\n\n{' '.join(tags)}"
    log(f"Compilation ready: {minutes} minutes, {len(clips)} stories")
    results = {}
    if not DRY_RUN:
        try:
            results["facebook"] = post_to_facebook(video, thumb, title, description) if REUSE_FB() else None
            log("Posted compilation to Facebook:", results["facebook"])
        except Exception as e:
            log("FACEBOOK FAILED:", e)
        if youtube_ready() and extras.yt_extra_ok():
            try:
                results["youtube"] = post_to_youtube(video, thumb, title, description, tags, lang)
                log("Posted compilation to YouTube:", results["youtube"])
                extras.yt_add_to_playlist(results["youtube"], L["playlist"], lang)
            except Exception as e:
                log("YouTube compilation skipped:", str(e)[:200])
        history.append({"date": now.isoformat(timespec="minutes"), "lang": lang, "kind": "compilation",
                        "title": title, **results})
        save_history(history)


# ----------------------------------------------------------------- the Reel: a film trailer
def _card(path, lines, sizes, colors, bg=None):
    """a 9:16 title card: big text on black (or on a dark picture)"""
    from PIL import ImageEnhance
    VW, VH = 720, 1280
    if bg and os.path.exists(bg):
        img = Image.open(bg).convert("RGB")
        s = max(VW / img.width, VH / img.height)
        img = img.resize((int(img.width * s) + 1, int(img.height * s) + 1))
        img = img.crop(((img.width - VW) // 2, (img.height - VH) // 2, (img.width - VW) // 2 + VW, (img.height - VH) // 2 + VH))
        img = ImageEnhance.Brightness(img).enhance(0.35)
    else:
        img = Image.new("RGB", (VW, VH), (0, 0, 0))
    d = ImageDraw.Draw(img)
    blocks = []
    for text, size, col in zip(lines, sizes, colors):
        rows, f, sz = extras._fit_text(d, extras.no_tofu(text), FONT, VW - 80, size, lines_max=3)
        blocks.append((rows, f, sz, col))
    total = sum(len(r) * int(sz * 1.35) for r, f, sz, c in blocks) + 30 * (len(blocks) - 1)
    y = (VH - total) // 2
    for rows, f, sz, col in blocks:
        for r in rows:
            tw = d.textlength(r, font=f)
            d.text(((VW - tw) / 2, y), r, font=f, fill=col, stroke_width=max(3, sz // 14), stroke_fill=(0, 0, 0))
            y += int(sz * 1.35)
        y += 30
    img.save(path, quality=92)
    return path


def _still_clip(img, sound, dur, out, zoom=False):
    VW, VH = 720, 1280
    wav = out + ".wav"
    np = _np()
    a = np.zeros(int(SR * dur))
    if sound is not None:
        a[:min(len(a), len(sound))] += sound[:len(a)]
    write_wav(wav, a)
    z = (f"zoompan=z='min(1+0.0035*on,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(dur * FPS) + 1}"
         f":s={VW}x{VH}:fps={FPS}," if zoom else "")
    run(["ffmpeg", "-y", "-loop", "1", "-i", img, "-i", wav, "-t", f"{dur:.2f}",
         "-vf", f"scale={VW}:{VH},{z}format=yuv420p", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", "-shortest", out])
    return out


def _video_clip(video, st, dur, out, text=""):
    """a moment of the film, shown big in 9:16 (blurred copy behind), with its own sound and its words as a
    big caption (the picture without the wide video's subtitles, so nothing is cut off)"""
    VW, VH = 720, 1280
    fh = int(VH * 0.62) // 2 * 2
    fw = int(fh * 16 / 9) // 2 * 2
    clean_v = os.path.join(WORK, "joined.mp4")           # the film before the subtitles were burned in
    src_v = clean_v if os.path.exists(clean_v) else video
    src_a = os.path.join(WORK, "full.wav") if src_v == clean_v else video
    cap = os.path.join(WORK, os.path.basename(out) + ".png")
    img = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    top_t, top_s = STATE.get("trailer_top") or ("", "")
    if top_t:                                       # the story's title and tag line at the top, all through
        d0 = ImageDraw.Draw(img)
        y0 = 34
        for t_, sz_, col_ in ((top_t, 84, (255, 215, 0, 255)), (top_s, 36, (255, 255, 255, 255))):
            if not t_:
                continue
            rows_, f_, s_ = extras._fit_text(d0, extras.no_tofu(t_), FONT, VW - 70, sz_, lines_max=2)
            for r_ in rows_:
                tw = d0.textlength(r_, font=f_)
                d0.text(((VW - tw) / 2, y0), r_, font=f_, fill=col_, stroke_width=max(3, s_ // 12), stroke_fill=(0, 0, 0, 255))
                y0 += int(s_ * 1.3)
    if text:
        d = ImageDraw.Draw(img)
        rows, f, sz = extras._fit_text(d, text, FONT, VW - 70, 46, lines_max=3)
        y = int(VH * 0.83) - len(rows) * int(sz * 1.3) // 2
        for r in rows:
            tw = d.textlength(r, font=f)
            d.text(((VW - tw) / 2, y), r, font=f, fill=(255, 230, 0, 255), stroke_width=4, stroke_fill=(0, 0, 0, 255))
            y += int(sz * 1.3)
    img.save(cap)
    fc = (f"[0:v]split[a][b];[a]scale=-2:{VH},crop={VW}:{VH},boxblur=22:2,eq=brightness=-0.3[bg];"
          f"[b]scale={fw}:{fh},crop={VW}:{fh}[fg];[bg][fg]overlay=0:{(VH - fh) // 2}[m];[m][2:v]overlay=0:0,"
          "format=yuv420p[v]")
    run(["ffmpeg", "-y", "-ss", f"{st:.2f}", "-t", f"{dur:.2f}", "-i", src_v, "-ss", f"{st:.2f}", "-t", f"{dur:.2f}",
         "-i", src_a, "-i", cap, "-filter_complex", fc, "-map", "[v]", "-map", "1:a", "-af", "afade=t=in:d=0.08",
         "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k",
         "-ar", "44100", "-ac", "2", "-t", f"{dur:.2f}", out])
    return out


def _said_key(s):
    return re.sub(r"[^\wঀ-৿ऀ-ॿ]", "", extras.strip_tags(str(s)))


def same_said(a, b):
    """v102: two sentences that a listener hears as the SAME thing (a few words changed is still the same)"""
    from difflib import SequenceMatcher
    ka, kb = (_said_key(a), _said_key(b)) if not isinstance(a, tuple) else (a[0], b[0])
    if len(ka) < 14 or len(kb) < 14:
        return False
    short, long_ = sorted((ka, kb), key=len)
    return (len(short) >= 18 and short in long_) or SequenceMatcher(None, ka, kb).ratio() >= 0.8


def cold_open_hook(scenes, story, lang):
    """v102: THE OPENING IS NEVER A COPY. The video used to open with a line taken from the middle of the story -
    so it was heard twice (16 Nov 2026: 'ek line 2 bar'). Now the gripping moment is chosen the same way, but the
    line heard at the start is a NEW line in the same voice (the writer's "cold_open", or written now): when the
    story gets there, everything is heard for the first time."""
    hk = pick_hook(scenes, story)
    if not hk:
        return None
    hi, take = hk
    said = [x for sc in scenes for ln in sc.get("lines") or [] for x in split_sentences(str(ln.get("text", "")))]
    ok_ = lambda tx: (6 <= len(_said_key(tx)) and len(tx) <= 120
                      and not any(same_said(tx, s_) for s_ in said)
                      and not any(same_said(s1, s_) for s1 in split_sentences(tx) for s_ in said))
    base = dict(take[0])
    co = story.get("cold_open")
    text = ""
    if isinstance(co, dict) and str(co.get("text", "")).strip():
        text = str(co["text"]).strip()
        names_ = {str(c.get("name", "")).lower(): c.get("name") for c in story.get("characters") or [] if isinstance(c, dict)}
        if str(co.get("speaker", "")).lower() in names_:          # (only a person of the story - its voice exists)
            base["speaker"] = names_[str(co["speaker"]).lower()]
        elif str(co.get("speaker", "")).lower().startswith("narrat"):
            base["speaker"] = "narrator"
    elif isinstance(co, str):
        text = co.strip()
    if not (text and ok_(text)):
        text = ""
        ans = _gem_json(
            f"A {LANGS[lang]['name']} horror audio story. Its most gripping moment is this line by "
            f"{base.get('speaker', 'narrator')}: \"{extras.strip_tags(str(take[0].get('text', '')))}\""
            + (f" (and the answer: \"{extras.strip_tags(str(take[1].get('text', '')))}\")" if len(take) > 1 else "")
            + f"\nStory so far: {str(story.get('summary') or story.get('description') or '')[:900]}\n"
            "Write ONE NEW line for the very first seconds of the video (before the title), spoken by the SAME "
            "person, that makes people stay: a threat, a terrified cry, a question that chills. Max 14 words. It must "
            "NOT repeat or copy any line of the story (different words), must not tell the ending. "
            + ("Pure Kolkata cholit Bengali. " if lang == "bn" else "")
            + 'Answer ONLY JSON: {"text": "the line"}', temp=0.8, strong=True)
        if isinstance(ans, dict) and ok_(str(ans.get("text", "")).strip()):
            text = str(ans["text"]).strip()
    if not text:
        log("  opening: no new line - the video starts with the title (no line is ever heard twice)")
        return None
    for k in ("voice_text", "sfx", "en"):
        base.pop(k, None)
    base["text"] = text
    log(f"  opening (a new line, not a copy): {text[:80]}")
    return hi, [base]


def no_line_twice(parts):
    """v102: the last safety net before the voices - over the WHOLE video (opening, story, ending, what comes next):
    a sentence that the listener has already heard is taken out (only that sentence; a line left empty goes, with
    its picture)."""
    heard, removed = [], 0
    for p in parts:
        lines, shots = p.get("lines") or [], p.get("shots")
        keep_l, keep_s = [], []
        for k, ln in enumerate(lines):
            tx = str(ln.get("text", ""))
            sents = split_sentences(tx) or [tx]
            keep = []
            for s_ in sents:
                ks = (_said_key(s_),)
                if len(ks[0]) >= 14 and any(same_said(ks, h) for h in heard):
                    removed += 1
                    continue
                keep.append(s_)
                heard.append(ks)
            if len(keep) != len(sents):
                ln["text"] = " ".join(keep).strip()
                ln.pop("voice_text", None)
            if str(ln.get("text", "")).strip() or not tx.strip():
                keep_l.append(ln)
                if shots is not None:
                    keep_s.append(shots[k] if k < len(shots) else None)
        if len(keep_l) != len(lines):
            p["lines"] = keep_l or [{"speaker": "narrator", "text": "..."}]
            if shots is not None:
                p["shots"] = keep_s
    if removed:
        log(f"  {removed} sentence(s) heard earlier in the video taken out (no line is said twice)")
    return removed


def pick_hook(scenes, story):
    """The first 5-8 seconds decide everything (Facebook: most viewers leave in 2-3 seconds). So the video
    opens with ONE gripping moment from the middle of the story - a scream, the ghost's line, a terrified
    question - never the ending (no spoiler). Returns (scene index, [1-2 lines]) or None."""
    n = len(scenes)
    if n < 4:
        return None
    ghosts = {str(c.get("name", "")).lower() for c in story.get("characters", [])
              if str(c.get("kind", "")).startswith("ghost")}
    best, bs = None, -9
    for i in range(max(1, n // 4), max(2, int(n * 0.7))):
        lines = scenes[i].get("lines") or []
        for j, ln in enumerate(lines):
            tx = extras.strip_tags(str(ln.get("text", ""))).strip()
            if not 12 <= len(tx) <= 110:
                continue
            spk = str(ln.get("speaker", "narrator")).lower()
            sc = ((3 if ln.get("jump_scare") or ln.get("ghost_laugh") else 0) + (2 if spk in ghosts else 0)
                  + (0 if spk.startswith("narrat") else 2) + (1 if any(ch in tx for ch in "!?") else 0)
                  + (1 if str(ln.get("emotion", "")).lower() in ("terrified", "scream", "fear", "panic", "whisper",
                                                                    "eerie", "shocked") else 0))
            if sc > bs:
                best, bs = (i, j), sc
    if not best or bs < 3:
        return None
    i, j = best
    lines = scenes[i]["lines"]
    take = [dict(lines[j])]
    if j + 1 < len(lines) and len(str(lines[j + 1].get("text", ""))) <= 70 and \
            not str(lines[j + 1].get("speaker", "narrator")).lower().startswith("narrat"):
        take.append(dict(lines[j + 1]))                 # the answer / scream that follows it
    for ln in take:                                    # straight in: no held silence before the first words
        for k in ("guess", "jump_scare", "_revealed"):
            ln.pop(k, None)
    return i, take


def reel_words(story, title):
    """v108: the BIG words on top of a Reel - the thumbnail's frightening words ('গাছ থেকে ঝুলছে ওটা কে?'): on our page
    the Reels with these got 200-420 views, the ones with only the title 4-150"""
    try:
        w = str(extras.thumb_words(story, title) or "").strip()
    except Exception:
        w = ""
    return w or re.sub(r"\s*\|.*$", "", title).strip()


def link_place(L):
    """where the Reel sends people for the full story (v108: the link is in the first comment, not the caption)"""
    if env("REEL_LINK_IN_CAPTION") == "1":
        return L["link_below"]
    return "পুরো গল্পের লিংক কমেন্টে" if L.get("name") == "Bengali" else "पूरी कहानी का लिंक कमेंट में"


def make_trailer(video, story, title, lang, L, out, slot_hour, special):
    STATE["trailer_top"] = (reel_words(story, title), re.sub(r"\s*\|.*$", "", title).strip())
    """A cinema-trailer Reel (under a minute): a quiet cold open, title cards, quick cuts of the scariest moments
    with hits in between, a held breath ... then the ghost's face, and the show's title card with the time."""
    np = _np()
    part_times, segs = TIMELINE
    if len(part_times) < 3:
        raise RuntimeError("too short for a trailer")
    st0, st1 = part_times[min(STORY_PART[0], len(part_times) - 2)], part_times[-1]   # the story (not hook/title)
    limit = st0 + (st1 - st0) * 0.78                   # never show the ending
    # only WHOLE lines (never cut in the middle of a sentence), short enough to keep the trailer under a minute
    cand = [(s, d, nar, tx) for s, d, nar, tx in segs if st0 <= s < limit and 1.2 < d <= 7.5]
    if len(cand) < 3:
        raise RuntimeError("not enough moments")
    scary = {str(ln.get("text", "")).strip() for sc in story.get("scenes", []) for ln in sc.get("lines", [])
             if ln.get("jump_scare") or ln.get("ghost_laugh") or ln.get("sfx")}
    ghosts = {str(c.get("name", "")).lower() for c in story.get("characters", []) if str(c.get("kind", "")).startswith("ghost")}
    ghost_lines = {str(ln.get("text", "")).strip() for sc in story.get("scenes", []) for ln in sc.get("lines", [])
                   if str(ln.get("speaker", "")).lower() in ghosts}
    score = lambda c: ((0 if c[2] else 2) + (1 if any(ch in c[3] for ch in "!?") else 0)
                       + (3 if c[3].strip() in scary else 0) + (2 if c[3].strip() in ghost_lines else 0)
                       - max(0, c[1] - 5) * 0.5)
    import bisect
    scene_of = lambda c: bisect.bisect_right(part_times, c[0])       # which scene this moment belongs to
    best = {}                                        # never the same scene (picture) or the same words twice
    for c in cand:
        s = scene_of(c)
        if s not in best or score(c) > score(best[s]):
            best[s] = c
    chosen = sorted(best.values(), key=score, reverse=True)
    picks, words = [], set()
    budget = 40.0                                    # seconds of story moments (+ the cards = under a minute)
    for c in chosen:
        w = re.sub(r"[^\wঀ-৿ऀ-ॿ]", "", c[3])[:30]
        if w in words or any(abs(c[0] - p[0]) < 6 for p in picks) or c[1] + 0.4 > budget:
            continue
        words.add(w)
        picks.append(c)
        budget -= c[1] + 0.4
        if len(picks) == 6:
            break
    picks.sort(key=lambda c: c[0])
    if len(picks) < 2:
        raise RuntimeError("not enough different moments")
    rnd = np.random.default_rng(7)
    hit = synth("scare_hit", int(SR * 1.2), rnd) * 0.9
    boom = synth("scare_hit", int(SR * 2.0), rnd)
    parts, k = [], 0

    def nxt(name):
        nonlocal k
        k += 1
        return os.path.join(WORK, f"tr_{k:02d}_{name}.mp4")
    black = os.path.join(WORK, "tr_black.jpg")
    Image.new("RGB", (720, 1280), (0, 0, 0)).save(black)
    hook = str(story.get("thumbnail_text") or "").strip()
    # v92 (Facebook's own numbers: 79% left in the first 3 seconds of a quiet opening): the trailer now OPENS on its
    # most frightening short moment - a ghost's line, a scream, a jump scare - mid-sentence, no title first
    if env("TRAILER_SHOCK_OPEN") != "0":
        shock = [c for c in picks if c[1] <= 4.5] or picks
        style_ = STATE.get("hook_style") or "voice"     # v95: two kinds of openings, the better one learned
        if style_ == "sound":
            open_score = lambda c: score(c) + (4 if c[3].strip() in scary else 0) + (1 if "!" in c[3] else 0)
        else:
            open_score = lambda c: score(c) + (4 if c[3].strip() in ghost_lines else 0) + (0 if c[2] else 1)
        first = max(shock, key=open_score)
        log(f"  trailer opens with a {'scream / sound' if style_ == 'sound' else 'frightening line'}: {first[3][:50]}")
        picks = [first] + [c for c in picks if c is not first]
    else:
        first = picks[0]
    parts.append(_video_clip(video, first[0] - 0.15, first[1] + 0.4, nxt("open"), first[3]))
    if hook:
        parts.append(_still_clip(_card(os.path.join(WORK, "tr_c1.jpg"), [hook], [64], [(255, 255, 255)]),
                     boom, 1.8, nxt("card")))
    for c in picks[1:4]:
        parts.append(_still_clip(black, hit, 0.3, nxt("flash")))
        parts.append(_video_clip(video, c[0] - 0.15, c[1] + 0.4, nxt("cut"), c[3]))
    when = when_words(lang, slot_hour, 0) + (" পুরো গল্প" if lang == "bn" else " पूरी कहानी")
    if extras.PUBLISH.get("at") and extras.PUBLISH["at"] > dt.datetime.now(extras.IST):
        parts.append(_still_clip(_card(os.path.join(WORK, "tr_c2.jpg"), [when], [70], [(255, 40, 40)]),
                     boom, 1.4, nxt("when")))
    for c in picks[4:]:
        parts.append(_still_clip(black, hit, 0.25, nxt("flash")))
        parts.append(_video_clip(video, c[0] - 0.15, c[1] + 0.4, nxt("fast"), c[3]))
    g = story.get("guess") if isinstance(story.get("guess"), dict) else {}
    opts = [str(x) for x in (g.get("options") or [])][:3]
    if g.get("question") and len(opts) == 3 and not NO_BAIT:   # the viewers' puzzle: they comment 1, 2 or 3
        nums = "১২৩" if lang == "bn" else "123"
        qcard = _card(os.path.join(WORK, "tr_cq.jpg"),
                      [str(g["question"])] + [f"{nums[i]}) {o}" for i, o in enumerate(opts)] + [L["guess_card"]],
                      [52, 42, 42, 42, 40], [(255, 255, 255)] + [(255, 225, 0)] * 3 + [(255, 70, 70)])
        parts.append(_still_clip(qcard, hit, 3.2, nxt("guess")))
    # a held breath ... the ghost
    parts.append(_still_clip(black, synth("heartbeat", int(SR * 1.4), rnd) * 0.6, 1.4, nxt("breath")))
    gface = os.path.join(WORK, "ghost_face.jpg")
    ghost_img = gface if os.path.exists(gface) else os.path.join(WORK, "thumb_base.jpg")
    scream = None
    try:
        gl = ghost_laugh_sound("female", rnd)
        if gl is not None:
            scream = gl * 0.9
    except Exception:
        pass
    sc = boom.copy()
    if scream is not None:
        sc = np.concatenate([sc, np.zeros(max(0, len(scream) - len(sc)))])
        sc[:len(scream)] += scream
    parts.append(_still_clip(ghost_img, sc, 2.4, nxt("ghost"), zoom=True))
    show = SHOW_NAME[lang].get(slot_hour, SHOW_NAME[lang][EVENING])
    if special == "karna" or special in NEW_SERIES:
        show = series_label(special, L)
    clean = re.sub(r"[^\w\sऀ-ॿঀ-৿,।!?'-]", "", title).strip()
    final = _card(os.path.join(WORK, "tr_c3.jpg"), [show, clean, when if when else "", L["follow"], link_place(L)], [50, 66, 46, 40, 40],
                  [(200, 200, 200), (255, 225, 0), (255, 60, 60), (255, 255, 255), (120, 220, 255)], bg=ghost_img)
    parts.append(_still_clip(final, signature_sting(), 3.4, nxt("title")))
    lst = os.path.join(WORK, "trailer.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(p)}'\n" for p in parts)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "22", "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-movflags", "+faststart", out])
    return out


def trilogy_windows(segs, part_times, n=3, max_len=48.0):
    """n back-to-back pieces of the story (from its real start), each ending at the end of a line - only the first
    ~60% of the story (never the ending)"""
    if len(part_times) < 3 or not segs:
        return []
    st = part_times[min(STORY_PART[0], len(part_times) - 2)]
    limit = st + (part_times[-1] - st) * 0.6
    out, cur = [], max(0.0, st - 0.2)
    for _ in range(n):
        end = cur
        for s, d, *_r in segs:
            if s >= cur and s + d <= limit and s + d - cur <= max_len:
                end = s + d
        if end - cur < 20:
            break
        out.append((cur, end + 0.4))
        cur = end + 0.05
    return out if len(out) == n else []


def reel_trilogy(video, story, title, L, fb_full):
    """v101: the 8 PM story's gripping beginning as 3 Facebook Reels on the next 3 days (12:30 PM), each ending on a
    cliffhanger and pointing to the full story"""
    wins = trilogy_windows(TIMELINE[1], TIMELINE[0])
    if not wins:
        raise RuntimeError("story too short for 3 pieces")
    clean = re.sub(r"\s*\|.*$", "", title).strip()
    ids = []
    base_day = dt.datetime.now(extras.IST).replace(hour=12, minute=30, second=0, microsecond=0)
    for k, (s, e) in enumerate(wins, 1):
        out = os.path.join(WORK, f"trilogy_{k}.mp4")
        extras.make_teaser(video, s, e, out, FONT, clean, (f"পর্ব {k}/৩ - পুরো গল্প link-এ" if L.get("name") == "Bengali"
                                                        else f"भाग {k}/3 - पूरी कहानी link में"), WORK,
                           tagline=str(story.get("tagline") or ""), colors=((255, 230, 0), (150, 0, 20)))
        desc = (f"{clean} - পর্ব {k}/৩ 👻\n\n" + ("▶ বাকিটা কাল এই সময়ে - " if k < 3 else "") +
                f"পুরো গল্প এখনই শুনুন: {fb_full}")
        ids.append(extras.fb_post_reel(out, desc, at=base_day + dt.timedelta(days=k)))
    log(f"Reel trilogy: 3 parts scheduled for the next 3 days at 12:30 PM ({', '.join(str(i) for i in ids)})")
    return ids


def grow(video, story, title, lang, L, tags, results, history, page):
    """Extra reach after the main post: Reel + Short teaser, first comment, playlist. Never stops the run."""
    out = {}
    part_times, segs = TIMELINE
    teaser = os.path.join(WORK, "teaser.mp4")
    try:
        try:                                         # a cinema trailer (ghost and the time at the end)
            if env("HOOK_TEST") != "0":
                STATE["hook_style"] = extras.hook_pick(HOOK_FILE, history)
            make_trailer(video, story, title, lang, L, teaser, STATE.get("slot_hour", EVENING), STATE.get("special"))
            log(f"Trailer ready ({duration(teaser):.0f} s)")
        except Exception as e:
            log("  trailer not made, plain teaser:", str(e)[:200])
            st, en = extras.pick_window(segs, part_times, story.get("teaser_scene") or 2)
            extras.make_teaser(video, st, en, teaser, FONT, reel_words(story, title), link_place(L), WORK,
                               tagline=re.sub(r"\s*\|.*$", "", title).strip(), colors=((255, 230, 0), (200, 0, 20)))
            log(f"Teaser ready ({en - st:.0f} s, from {st:.0f} s)")
    except Exception as e:
        log("  teaser skipped:", str(e)[:200])
        teaser = None
    if DRY_RUN:
        return out
    question = str(story.get("comment_question", "")).strip()
    fb_full = f"https://www.facebook.com/watch/?v={results['facebook']}" if results.get("facebook") else page
    short_desc = f"{title}\n\n{L['full_link']} {fb_full}\n\n{' '.join(tags[:5])}"   # the FULL story's own link
    # v108: a Reel that sends people away is watched less - no link in the Reel's words (the frightening line +
    # 3 hashtags); the full story's link becomes the Reel's first comment (posted once the Reel is live)
    if env("REEL_LINK_IN_CAPTION") != "1":
        short_desc = "\n\n".join(x for x in (reel_words(story, title), re.sub(r"\s*\|.*$", "", title).strip(),
                                              " ".join(tags[:3])) if x)

    def link_comment(rid, after=None):
        if rid and env("REEL_LINK_IN_CAPTION") != "1":
            extras.PENDING.append(dict({"id": str(rid), "text": f"{L['full_link']} {fb_full}"},
                                       **({"after": after.timestamp() + 300} if after else {})))
    if teaser and env("FB_REELS") != "0":
        extras.FEED["priority"] = True               # (the story's own Reel always goes - FEED_CAP is for extras)
        try:
            pub = extras.PUBLISH.get("at")
            now_ = dt.datetime.now(extras.IST)
            if pub and (pub - now_).total_seconds() > 40 * 60 and env("FB_TEASER_BEFORE") == "1":
                # v81: the teaser (cut from this finished video - no extra voice) goes out NOW, before the story
                sl_ = STATE.get("slot_hour", EVENING)
                when_ = (SLOT_BN.get(sl_, "") + "য়") if lang == "bn" else ""
                promo = (f"{re.sub(r'[|].*$', '', title).strip()}\n\n👻 পুরো গল্প আজ {when_}, এই পেজেই। "
                         f"আলো নিভিয়ে শুনবেন।\n\n{' '.join(tags[:5])}" if lang == "bn" else short_desc)
                out["fb_reel"] = extras.fb_post_reel(teaser, promo, at=now_ + dt.timedelta(minutes=12))
                log("Teaser Reel (from the finished video) posted BEFORE the story:", out["fb_reel"])
            elif pub and pub > now_ + dt.timedelta(minutes=15):
                # v86: a Reel before the story got ~3 views (nothing to click yet) - now it comes 10 minutes AFTER
                # the story is out, with the full story's link
                out["fb_reel"] = extras.fb_post_reel(teaser, short_desc, at=pub + dt.timedelta(minutes=10))
                log("Facebook Reel scheduled 10 minutes after the story:", out["fb_reel"])
            else:
                out["fb_reel"] = extras.fb_post_reel(teaser, short_desc)
                log("Posted Facebook Reel:", out["fb_reel"])
            link_comment(out.get("fb_reel"))
        except Exception as e:
            log("  Facebook Reel skipped:", str(e)[:200])
        finally:
            extras.FEED["priority"] = False
        try:                                     # the teaser on the page Story too (24 h, top of the feed)
            out["fb_story"] = extras.fb_post_story(teaser)
            if out["fb_story"]:
                log("Shared to Facebook Story:", out["fb_story"])
        except Exception as e:
            log("  Facebook Story skipped:", str(e)[:200])
        # v108 (followers were leaving: ~12 posts a day, 3-4 Reels of the SAME story): one Reel per story - the
        # second Reel and the 3-day Reel series only when switched on (REEL_TRILOGY = 1, SECOND_REEL = 1)
        trilogy = STATE.get("slot_hour") == EVENING and env("REEL_TRILOGY") == "1"
        if trilogy:
            try:                                     # v101: the story's gripping start as 3 Reels on 3 days
                out["fb_trilogy"] = reel_trilogy(video, story, title, L, fb_full)
            except Exception as e:
                log("  Reel trilogy skipped:", str(e)[:200])
                trilogy = False
        # v117: Facebook's page tip says Reels get ~13x more views - the second Reel (another moment of the story) is
        # ON again, but the next day (REEL2_HOURS, default 20: the 2 PM story's at 10 AM, the 8 PM story's at 4 PM),
        # never two of the same story close together; its own allowance (REEL_EXTRA, default 2 a day). SECOND_REEL=0 off.
        if env("SECOND_REEL") != "0" and not trilogy and not MOCK:
            try:
                pt_, sg_ = TIMELINE[0], TIMELINE[1]
                s2, e2 = extras.pick_window(sg_, pt_, max(2, (len(pt_) * 3) // 5))
                reel2 = os.path.join(WORK, "reel2.mp4")
                extras.make_teaser(video, s2, e2, reel2, FONT, re.sub(r"\s*\|.*$", "", title).strip(), L["cta"], WORK,
                                   tagline=str(story.get("tagline") or story.get("thumbnail_text") or ""))
                base = extras.PUBLISH.get("at") or dt.datetime.now(extras.IST)
                hrs = float(env("REEL2_HOURS") or 20)
                at2 = max(base, dt.datetime.now(extras.IST)) + dt.timedelta(hours=hrs)
                out["fb_reel2"] = extras.fb_post_reel(reel2, short_desc, at=at2, kind="reel2")
                link_comment(out.get("fb_reel2"), after=at2)
                log(f"Second Facebook Reel scheduled ({hrs:.0f} hours later):", out["fb_reel2"])
            except Exception as e:
                log("  second Reel skipped:", str(e)[:200])
    if teaser and env("INSTAGRAM") == "1":           # only if you switch Instagram on (secret INSTAGRAM = 1)
        try:
            out["ig_reel"] = extras.ig_post_reel(teaser, short_desc)
            log("Posted Instagram Reel:", out["ig_reel"])
        except Exception as e:
            log("  Instagram Reel skipped:", str(e)[:200])
    if results.get("youtube"):
        try:
            pl_name = story.get("_playlist") or L["playlist"]
            pid = extras.yt_add_to_playlist(results["youtube"], pl_name, lang)
            log("  added to YouTube playlist")
            try:                                     # v68: the playlist as a podcast (YouTube + YouTube Music)
                yt_podcast(pid, pl_name, lang)
            except Exception as e:
                log("  podcast skipped:", str(e)[:150])
            if story.get("_theme_pl") and story.get("_theme_pl") != story.get("_playlist"):
                extras.yt_add_to_playlist(results["youtube"], story["_theme_pl"], lang)
                log(f"  added to the themed playlist: {story['_theme_pl']}")
        except Exception as e:
            log("  playlist skipped:", str(e)[:200])
        if (teaser and extras.yt_extra_ok() and env("YT_SHORTS") != "0"
                and extras.shorts_today(history) < int(env("YT_SHORTS_PER_DAY") or 2)):
            try:
                desc = f"{L['full_link']} https://youtu.be/{results['youtube']}\n\n{title}\n{' '.join(tags[:5])}"
                loc = extras.shorts_localizations(extras.yt_localizations(title, desc, lang, env("GEMINI_API_KEY")),
                                                  desc)
                out["yt_short"] = post_to_youtube(teaser, None, f"{title[:80]} #Shorts", desc, tags, lang, loc)
                log("Posted YouTube Short:", out["yt_short"])
                try:                                 # v86: the way from the Short to the full story, right under it
                    extras.yt_comment(out["yt_short"], ("▶ পুরো গল্পটা এখানে: " if lang == "bn" else "▶ पूरी कहानी यहाँ: ")
                                      + f"https://youtu.be/{results['youtube']}")
                except Exception as e:
                    log("  Short's link comment skipped:", str(e)[:120])
            except Exception as e:
                log("  YouTube Short skipped:", str(e)[:200])
    if results.get("facebook"):
        try:                                          # closed captions (CC) on the Facebook video
            extras.fb_add_captions(results["facebook"], segs, lang,
                                   {str(ln.get("text", "")).strip(): str(ln.get("en", "")).strip()
                                    for sc in story.get("scenes", []) for ln in sc.get("lines", []) if ln.get("en")})
        except Exception as e:
            log("  Facebook captions skipped:", str(e)[:160])
    if results.get("youtube") and extras.yt_extra_ok():
        try:                                          # English subtitles: more people can follow, better search
            tr = {str(ln.get("text", "")).strip(): str(ln.get("en", "")).strip()
                  for sc in story.get("scenes", []) for ln in sc.get("lines", []) if ln.get("en")}
            srt = extras.write_srt(segs, tr, os.path.join(WORK, "subs_en.srt"))
            if srt:
                extras.yt_upload_captions(results["youtube"], srt)
                log("  English subtitles added on YouTube")
        except Exception as e:
            log("  subtitles skipped:", str(e)[:160])
        if lang == "bn" and env("HINDI_SUBS") != "0":
            try:                                      # v82: Hindi subtitles - Hindi-speaking viewers can follow too
                hi_ = extras.translate_lines([s[3] for s in segs], "Hindi")
                srt_hi = extras.write_srt(segs, hi_, os.path.join(WORK, "subs_hi.srt"))
                if srt_hi:
                    extras.yt_upload_captions(results["youtube"], srt_hi, language="hi", name="हिन्दी")
                    log(f"  Hindi subtitles added on YouTube ({len(hi_)} lines)")
            except Exception as e:
                log("  Hindi subtitles skipped:", str(e)[:160])
    if results.get("facebook") and env("ANNOUNCE") != "0" and env("MODE") != "amavasya":
        try:                                          # "coming soon" post 2 hours before the next video
            nxt = extras.next_slot([NOON, EVENING], [EVENING])
            if nxt:
                slot, when, day = nxt
                words = f"{extras.DAY_WORDS[lang][day]} {extras.TIME_WORDS[lang][slot.hour]}"
                card = extras.announcement_card(os.path.join(WORK, "thumb_base.jpg"), FONT, L["ann1"], words,
                                                os.path.join(WORK, "announce.jpg"))
                extras.fb_schedule_photo(card, L["ann_msg"].format(when=words), when)
                log(f"  'coming soon' post scheduled for {when.strftime('%d %b %H:%M')} India time")
        except Exception as e:
            log("  announcement skipped:", str(e)[:160])
    live = extras.wait_for_publish()
    if question and results.get("facebook"):
        try:
            extras.comment_when_live(results["facebook"], question, live)
            log("  first comment posted on Facebook")
        except Exception as e:
            log("  Facebook comment skipped (needs pages_manage_engagement):", str(e)[:160])
    if question and results.get("youtube"):
        try:
            extras.yt_comment(results["youtube"], question)
            log("  first comment posted on YouTube")
        except Exception as e:
            log("  YouTube comment skipped:", str(e)[:160])
    return out


# ----------------------------------------------------------------- offline test helpers
def mock_story(lang):
    if lang == "bn":
        return {
            "title": "পুরনো বাড়ির শেষ প্রদীপ 🕯️", "thumbnail_text": "প্রদীপ নিজে জ্বলে!",
            "description": "রাত বারোটায় প্রদীপটা নিজে থেকে জ্বলে ওঠে...\nআপনি হলে কী করতেন?",
            "hashtags": ["#ভৌতিকগল্প", "#HorrorStory"], "setting": "old crumbling haveli at night",
            "characters": [{"name": "Rana", "gender": "male", "age": "adult", "kind": "human", "look": "man, grey shawl"},
                           {"name": "Mitali", "gender": "female", "age": "adult", "kind": "human", "look": "woman, red saree"},
                           {"name": "Chhaya", "gender": "female", "age": "old", "kind": "ghost", "look": "pale old woman in white"}],
            "thumbnail_image": {"characters": ["Chhaya"], "action": "ghost at window"},
            "scenes": [
                {"characters": ["Rana", "Mitali"], "action": "arrive", "place": "gate", "mood": "creepy",
                 "ambience": ["night crickets", "wind through trees"], "lines": [
                    {"speaker": "narrator", "text": "অনেক বছর পর রানা আর মিতালি তাদের পুরনো বাড়িতে ফিরল। চারদিক নিস্তব্ধ।", "emotion": "eerie",
                     "sfx": [{"sound": "old iron gate creaks open", "when": "after"}]},
                    {"speaker": "Mitali", "text": "এত অন্ধকার কেন? আলো জ্বালাও না!", "emotion": "scared", "sfx": []},
                    {"speaker": "Rana", "text": "দাঁড়াও, প্রদীপটা খুঁজছি।", "emotion": "whisper",
                     "sfx": [{"sound": "slow footsteps on wooden floor", "when": "during"}]}]},
                {"characters": ["Chhaya"], "action": "ghost", "place": "hall", "mood": "scare",
                 "ambience": ["wind howling"], "lines": [
                    {"speaker": "narrator", "text": "হঠাৎ দরজায় তিনবার টোকা পড়ল।", "emotion": "normal",
                     "sfx": [{"sound": "three knocks on door", "when": "after"}]},
                    {"speaker": "Chhaya", "text": "এতদিন পরে এলে?", "emotion": "eerie", "jump_scare": True, "sfx": []}]},
            ], "ending_line": "আর সেই প্রদীপ আজও জ্বলে।"}
    return {
        "title": "हवेली का आख़िरी दीया 🕯️", "thumbnail_text": "दीया खुद जलता है!",
        "description": "रात बारह बजे दीया अपने आप जल उठता है...\nआप होते तो क्या करते?",
        "hashtags": ["#BhootKiKahani", "#HorrorStory"], "setting": "old crumbling haveli at night",
        "characters": [{"name": "Raghav", "gender": "male", "age": "adult", "kind": "human", "look": "man, grey shawl"},
                       {"name": "Meera", "gender": "female", "age": "adult", "kind": "human", "look": "woman, red saree"},
                       {"name": "Chhaya", "gender": "female", "age": "old", "kind": "ghost", "look": "pale old woman in white"}],
        "thumbnail_image": {"characters": ["Chhaya"], "action": "ghost at window"},
        "scenes": [
            {"characters": ["Raghav", "Meera"], "action": "arrive", "place": "gate", "mood": "creepy",
             "sounds": ["wind", "crickets"], "lines": [
                {"speaker": "narrator", "text": "बरसों बाद राघव और मीरा अपनी पुरानी हवेली लौटे। चारों तरफ़ सन्नाटा था।"},
                {"speaker": "Meera", "text": "इतना अँधेरा क्यों है? रोशनी करो ना!"},
                {"speaker": "Raghav", "text": "रुको, दीया ढूँढ रहा हूँ।"}]},
            {"characters": ["Chhaya"], "action": "ghost", "place": "hall", "mood": "scare",
             "sounds": ["heartbeat", "creak"], "lines": [
                {"speaker": "narrator", "text": "अचानक दीया अपने आप जल उठा।"},
                {"speaker": "Chhaya", "text": "इतने साल बाद आए हो?"}]},
        ], "ending_line": "और वो दीया आज भी जलता है।"}


def mock_image(path, seed):
    rnd = random.Random(seed + hash(path) % 1000)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=(20 + y // 30, 25 + y // 25, 40 + y // 18))
    d.rectangle([700, 260, 1100, 640], fill=(50, 45, 40), outline=(10, 10, 10), width=6)
    d.ellipse([rnd.randint(380, 520), 300, 600, 420], fill=(200, 200, 190), outline=(0, 0, 0), width=5)
    d.rectangle([420, 410, 580, 660], fill=(220, 220, 215), outline=(0, 0, 0), width=5)
    img.save(path, quality=90)
    return True


def day_report():
    """After the night video: the day's report on Telegram."""
    try:
        if str(SLOT or "").endswith(f"@{EVENING}") and STATE.get("posted_now"):
            u = _jload(TTS_USAGE, {})
            hist = load_history()
            kinds = extras.best_kinds(hist, {k: v.get("bn", k) for k, v in HORROR_CATS.items()})
            chirp = (f"\nChirp গলা এই মাসে: {extras.chirp_used(TTS_USAGE)} / {env('CHIRP_MONTH_CAP') or 900000} অক্ষর"
                     if env("GOOGLE_TTS_KEY") else "")
            extras.daily_report(hist, "Daily Horror Story",
                                f"Gemini গলা: আজ {u.get('used', 0)} / {env('TTS_DAY_BUDGET') or 36} request খরচ"
                                + chirp + (f"\n{kinds}" if kinds else ""))
    except Exception as e:
        log("  daily report skipped:", str(e)[:120])


def _push_feed_log():
    try:
        push_now([extras.FEED_FILE], "page posts noted")
    except Exception:
        pass


if __name__ == "__main__":
    import atexit
    atexit.register(_push_feed_log)
    try:
        main()
    except SystemExit as e:                          # a stop with a reason -> the reason in Bengali on Telegram
        if e.code not in (None, 0):
            extras.fail_note(HERE, str(e.code), "ভূতের bot")
        raise
    except BaseException as e:
        extras.fail_note(HERE, f"{type(e).__name__}: {e}", "ভূতের bot")
        raise
    day_report()
