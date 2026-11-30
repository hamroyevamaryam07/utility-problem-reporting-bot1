
const API_URL = "https://utility-problem-reporting-bot1-1.onrender.com";

const tg = window.Telegram?.WebApp;

if (tg) {
    tg.ready();
    tg.expand();
}

const form = document.getElementById("reportForm");
const message = document.getElementById("message");
const submitButton = document.getElementById("submitButton");

function showMessage(text, success = false) {
    message.textContent = text;
    message.style.color = success ? "green" : "red";
}

function fileToBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();

        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(
            new Error("Rasmni o'qib bo'lmadi")
        );

        reader.readAsDataURL(file);
    });
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const utilityType = document.getElementById("utility").value;
    const address = document.getElementById("address").value.trim();
    const description = document.getElementById("description").value.trim();
    const photo = document.getElementById("photo").files[0];

    if (!utilityType || !address || !description) {
        showMessage("Barcha majburiy maydonlarni to'ldiring.");
        return;
    }

    if (photo && !photo.type.startsWith("image/")) {
        showMessage("Faqat rasm faylini yuklang.");
        return;
    }

    if (photo && photo.size > 8 * 1024 * 1024) {
        showMessage("Rasm hajmi 8 MB dan oshmasligi kerak.");
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Yuborilmoqda...";

    try {
        let image = null;

        if (photo) {
            image = await fileToBase64(photo);
        }

        const payload = {
            utility_type: utilityType,
            address: address,
            description: description,
            latitude: null,
            longitude: null,
            image: image
        };

        const response = await fetch(
            API_URL + "/api/v1/reports/with-image",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail
                    ? JSON.stringify(result.detail)
                    : "Server xatosi: " + response.status
            );
        }

        showMessage(
            "Murojaatingiz muvaffaqiyatli yuborildi! Raqam: #" +
            (result.id ?? "qabul qilindi"),
            true
        );

        form.reset();

        if (tg) {
            tg.HapticFeedback.notificationOccurred("success");
        }

    } catch (error) {
        console.error("API xatosi:", error);

        showMessage(
            "Murojaat yuborilmadi: " + error.message
        );

    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Murojaatni yuborish";
    }
});
