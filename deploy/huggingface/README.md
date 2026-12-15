# Hugging Face Spaces-এ nexsub (ফ্রি)

`nexsub` একটি Gradio অ্যাপ, তাই Hugging Face Spaces-এ সরাসরি চলে। নিচের ধাপগুলো অনুসরণ করুন।

## ১. নতুন Space বানান

1. https://huggingface.co/new-space
2. **Owner**: আপনার account · **Space name**: যেকোনো নাম
3. **Select the SDK**: `Gradio` · **Visibility**: Public বা Private
4. **Create Space**

## ২. ফাইল কপি করুন

Space-এর **Files** ট্যাব → `Add file` → `Create a new file` দিয়ে root-এ এই দুটি ফাইল বানান:

- `requirements.txt` → এই ফোল্ডারের `requirements.txt`-এর কন্টেন্ট
- `app.py` → এই ফোল্ডারের `app.py`-র কন্টেন্ট

অথবা git দিয়ে:

```bash
git clone https://huggingface.co/spaces/<আপনার-id>/<space-name>
cp deploy/huggingface/app.py deploy/huggingface/requirements.txt <space-name>/
cd <space-name>
git add . && git commit -m "Deploy nexsub" && git push
```

Space auto-build করে এবং কিছুক্ষণ পর URL-এ UI চলে আসে:
`https://huggingface.co/spaces/<আপনার-id>/<space-name>`

## ৩. পাসওয়ার্ড protect (ঐচ্ছিক)

Space Settings → **Repository secrets** → নতুন secret:

| Name | Value |
| --- | --- |
| `NEXSUB_UI_AUTH` | `user:your-strong-password` |

`app.py` সেটা পড়ে `nexsub.ui.parse_auth()` দিয়ে Gradio `auth`-এ দেয়। Secret না দিলে UI public থাকে।

## Docker SDK ব্যবহার করতে চাইলে

Space তৈরির সময় SDK হিসেবে **Docker** বেছে নিন এবং এই তিনটি ফাইল root-এ রাখুন:
`Dockerfile`, `requirements.txt`, `app.py`।

## GPU (ঐচ্ছিক)

- **সবচেয়ে সহজ:** Space Settings → Hardware → একটি GPU (T4/A10G) বেছে নিন (paid)। কোনো কোড বদলাতে হবে না—faster-whisper নিজে CUDA খুঁজে নেয়।
- **ফ্রি ZeroGPU (experimental):** Space-এ ZeroGPU enable করুন, তারপর `app_zerogpu.py`-র কন্টেন্ট `app.py`-তে কপি করুন। এটা `@spaces.GPU` দিয়ে `generate()` কে GPU-তে চালায়। GPU quota না থাকলে সাধারণ `app.py`-তে ফিরে যান।
- CPU (free) মোডে `int8` quantization ব্যবহৃত হয়—ছোট ফাইলে কাজ করবে, দীর্ঘ ভিডিও ধীর হবে।

## খেয়াল রাখার বিষয়

- প্রথম রানে Whisper মডেল Hugging Face ক্যাশে ডাউনলোড হয় (কয়েকশ MB)।
- Free Space ৪৮ ঘণ্টা inactivity-এ ঘুমায়; পরের হিটে আবার চালু হয় (কোল্ড স্টার্ট)।
- Output ফাইল Space-এর ভেতরে তৈরি হয়—UI থেকে ডাউনলোড করে নিন; দীর্ঘমেয়াদী storage-এর গ্যারান্টি নেই।
- Translation (`nexsub[translate]`) ইন্টারনেটে টেক্সট পাঠায়—সensitive কনটেন্টে বন্ধ রাখুন।

## সমস্যা হলে

- Build failure-এ `requirements.txt`-এর git+ লাইন চেক করুন; প্রয়োজনে Space-এ `pip install --upgrade "nexsub[ui] @ git+..."` দিয়ে retry করুন।
- UI না খুললে Log ট্যাব দেখুন; `NEXSUB_RUNTIME=server` প্রয়োজনে Space-এ Environment variable হিসেবে দিন।
- Burn-in (`--burn` / UI checkbox)-এর জন্য Dockerfile-এ `ffmpeg` আছে কি না দেখুন (আছে)।

---

মূল প্রজেক্ট: https://github.com/pabitra-senpai/nexsub
