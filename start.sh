
#!/bin/sh

python -m app.bot.run &
BOT_PID=$!

uvicorn app.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!

trap 'kill "$BOT_PID" "$API_PID" 2>/dev/null' INT TERM

while kill -0 "$BOT_PID" 2>/dev/null && kill -0 "$API_PID" 2>/dev/null
do
    sleep 2
done

kill "$BOT_PID" "$API_PID" 2>/dev/null
wait
exit 1
