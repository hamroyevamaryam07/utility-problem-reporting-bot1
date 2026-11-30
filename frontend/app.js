
const API_URL = "https://utility-problem-reporting-bot1-2.onrender.com";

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
        const data = new FormData();

        data.append("utility_type", utilityType);
        data.append("address", address);
        data.append("description", description);

        if (photo) {
            data.append("image", photo);
        }

        const response = await fetch(
            `${API_URL}/api/v1/reports/with-image`,
            {
                method: "POST",
                body: data
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                JSON.stringify(result.detail || result)
            );
        }

        showMessage(
            "Murojaat muvaffaqiyatli yuborildi! Raqam: #" + result.id,
            true
        );

        form.reset();

        tg?.HapticFeedback?.notificationOccurred("success");

    } catch (error) {
        console.error("API xatosi:", error);

        showMessage("Murojaat yuborilmadi: " + error.message);

    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Murojaatni yuborish";
    }
});
