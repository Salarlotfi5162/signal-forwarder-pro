import re
import logging

logger = logging.getLogger(__name__)

def parse_message(text):
    try:
        # Pattern for signals that have targets in a separate block
        match_full_buy_sell = re.search(r"⚫️(.*?/USDT)\s*(?:🟢BUY|🔴SELL).*?ENTRY:\s*([\d,.]+).*?SL:\s*([\d,.]+)(.*)", text, re.DOTALL | re.IGNORECASE)
        if match_full_buy_sell:
            targets_block = match_full_buy_sell.group(4)
            targets = re.findall(r"TP\d+:\s*([\d,.]+)", targets_block)
            if targets:
                signal_type = "LONG" if "BUY" in text.upper() else "SHORT"
                pair = match_full_buy_sell.group(1).strip().replace("/", " | ")
                entry = match_full_buy_sell.group(2).strip().replace(',', '')
                stop_loss = match_full_buy_sell.group(3).strip().replace(',', '')
                cleaned_targets = [t.replace(',', '') for t in targets]
                return {"type": "FULL", "data": {"type": signal_type, "pair": pair, "entry": entry, "targets": cleaned_targets, "stop_loss": stop_loss}}

        # Pattern for partial signals that will be updated later
        match_partial_buy_sell = re.search(r"⚫️(.*?/USDT)\s*(?:🟢BUY|🔴SELL).*?ENTRY:\s*([\d,.]+).*?SL:\s*([\d,.]+).*?\(.*?\)", text, re.DOTALL | re.IGNORECASE)
        if match_partial_buy_sell and 'TP1:' in text and not re.search(r"TP1:\s*[\d.]+", text, re.IGNORECASE):
            signal_type = "LONG" if "BUY" in text.upper() else "SHORT"
            pair = match_partial_buy_sell.group(1).strip().replace("/", " | ")
            entry = match_partial_buy_sell.group(2).strip().replace(',', '')
            stop_loss = match_partial_buy_sell.group(3).strip().replace(',', '')
            leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
            leverage = leverage_match.group(1).strip() if leverage_match else None
            return {"type": "PARTIAL", "data": {"type": signal_type, "pair": pair, "entry": entry, "stop_loss": stop_loss, "leverage": leverage}}

        # Pattern for update messages containing only targets
        if re.match(r"^\s*(🟢\s*TP\d+:\s*[\d,.]+\s*)+$", text.strip(), re.MULTILINE):
            targets = re.findall(r"TP\d+:\s*([\d,.]+)", text)
            if targets:
                cleaned_targets = [t.replace(',', '') for t in targets]
                return {"type": "UPDATE", "data": {"targets": cleaned_targets}}
        
        # Fallback to the generic full signal parser
        full_signal_data = parse_full_signal(text)
        if full_signal_data:
            return {"type": "FULL", "data": full_signal_data}

    except Exception as e:
        logger.error(f"خطا در پردازش نوع پیام: {e}", exc_info=True)
    return None

def parse_full_signal(text):
    # This function now acts as a fallback for various other formats
    
    # ------------------------------------------------------------------
    # 0. NEW USER REPORTED FORMAT (Generic Catch-All for "Trade Signal" style)
    # ------------------------------------------------------------------
    # Handles:
    # Trade Signal: 🟢 LONG / BUY ... Pair: #HYPEUSDT ...
    # Trade Signal: 🔴 SHORT ... Pair: #HYPEUSDT ...
    
    match_user_format = re.search(
        r"Trade Signal:.*?(LONG|SHORT).*?Pair:\s*#?([A-Z0-9]+)(?:USDT)?.*?Entry.*?:(.*?)(?:\(MARKET\))?\n.*?(?:Stop Loss|STOP|⛔️ STOP|⛔️STOP):\s*([\d\.]+).*?((?:(?:💰|TARGET)\s*(?:TP|TARGET)\s*(?:\d+)?\s*:\s*[\d\.]+\s*)+)(.*)",
        text, re.DOTALL | re.IGNORECASE
    )
    if match_user_format:
        signal_type = "LONG" if "LONG" in match_user_format.group(1).upper() else "SHORT"
        pair = match_user_format.group(2).strip() + " | USDT"
        entry = match_user_format.group(3).strip().replace(',', '')
        stop_loss = match_user_format.group(4).strip().replace(',', '')
        targets_block = match_user_format.group(5)
        remaining_text = match_user_format.group(6)
        
        # Try to match leverage if present in the remaining text
        leverage = None
        notes = remaining_text.strip()
        
        leverage_match = re.search(r"(?:Lev|Size|Leverage)\s*[:\s]\s*(.*)", remaining_text, re.IGNORECASE)
        if leverage_match:
             leverage_parts = re.split(r"[|\n]", leverage_match.group(1))
             leverage = leverage_parts[0].strip()
             
             # Remove the leverage line from notes to avoid duplication
             # We use the match object to find the exact span to remove, or just regex replace
             # The leverage match might be part of a line. 
             # Let's remove the whole line matching the leverage pattern.
             notes = re.sub(r".*(?:Lev|Size|Leverage)\s*[:\s]\s*.*", "", notes, flags=re.IGNORECASE).strip()
        
        targets = re.findall(r"(?:TP|TARGET)\s*(?:\d+)?\s*:\s*([\d\.]+)", targets_block, re.IGNORECASE)
        cleaned_targets = [t.replace(',', '') for t in targets]
        
        return {
            "type": signal_type,
            "pair": pair,
            "entry": entry,
            "targets": cleaned_targets,
            "stop_loss": stop_loss,
            "leverage": leverage,
            "notes": notes
        }

    # ------------------------------------------------------------------
    # 0.1 NEW USER REPORTED FORMAT (Simple Pair Start)
    # ------------------------------------------------------------------
    # SUIUSD
    # ↗️ LONG / 15M
    # LEV : 5-10
    # ENTERY POINT 1 :  MARKET ~ 0.0875
    # ...
    
    match_simple_pair = re.search(
        r"^\s*([A-Z0-9]+)(?:USDT|USD)?(.*?)\n.*?(LONG|SHORT).*?LEV\s*:\s*(.*?)\n.*?ENTERY POINT.*?\s*:\s*(.*?)\n.*?((?:⭐️TARGET\s*\d+\s*:\s*[\d\.]+\s*)+).*?STOP\s*:\s*([\d\.]+)",
        text, re.MULTILINE | re.DOTALL | re.IGNORECASE
    )
    if match_simple_pair:
        pair = match_simple_pair.group(1).strip() + " | USDT"
        notes = match_simple_pair.group(2).strip()
        signal_type = "LONG" if "LONG" in match_simple_pair.group(3).upper() else "SHORT"
        leverage = match_simple_pair.group(4).strip()
        entry = match_simple_pair.group(5).strip().replace('MARKET ~', '').strip()
        targets_block = match_simple_pair.group(6)
        stop_loss = match_simple_pair.group(7).strip()
        
        targets = re.findall(r"TARGET\s*\d+\s*:\s*([\d\.]+)", targets_block, re.IGNORECASE)
        cleaned_targets = [t.replace(',', '') for t in targets]

        return {
            "type": signal_type,
            "pair": pair,
            "entry": entry,
            "targets": cleaned_targets,
            "stop_loss": stop_loss,
            "leverage": leverage,
            "notes": notes
        }

    # ------------------------------------------------------------------
    # 1. NEW FORMAT SUPPORT (پشتیبانی از فرمت جدید شما)
    # ------------------------------------------------------------------
    # Matches:
    # ⚫️BTC/USDT or 📈LINK/USDT
    # 🔻Sell or 🟢Long
    # ⚪️ENTRY: ...
    # 🔴SL: ...
    # TP list...
    new_format_pattern = r"(?:⚫️|📈)\s*([A-Z0-9]+/[A-Z0-9]+)\s*.*?(?:🔻|🟢|🔴)\s*(Sell|Long|Short|Buy).*?⚪️\s*ENTRY\s*:\s*([\d,.]+).*?🔴\s*SL\s*:\s*([\d,.]+)(.*)"
    
    match_new = re.search(new_format_pattern, text, re.DOTALL | re.IGNORECASE)
    if match_new:
        pair = match_new.group(1).strip().replace("/", " | ")
        raw_type = match_new.group(2).strip().upper()
        
        # تشخیص نوع سیگنال
        signal_type = "LONG" if "LONG" in raw_type or "BUY" in raw_type else "SHORT"
        
        entry = match_new.group(3).strip().replace(',', '')
        stop_loss = match_new.group(4).strip().replace(',', '')
        targets_block = match_new.group(5) # بخش باقیمانده متن که شامل تارگت‌هاست

        # استخراج تارگت‌ها از بخش انتهایی
        targets = re.findall(r"TP\d+\s*:\s*([\d,.]+)", targets_block, re.IGNORECASE)
        cleaned_targets = [t.replace(',', '') for t in targets]

        if cleaned_targets:
            leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
            leverage = leverage_match.group(1).strip() if leverage_match else None
            return {
                "type": signal_type,
                "pair": pair,
                "entry": entry,
                "targets": cleaned_targets,
                "stop_loss": stop_loss,
                "leverage": leverage
            }
            
    # Final format
    match_final_format = re.search(
        r".*?(\w+\s*\|\s*USDT)\s*(?:(📈\s*LONG|📉\s*SHORT)).*?ENTRY\s*:\s*([\d\.]+).*?Take Profit\s*:\s*(.*?)(?:⛔️|⛔|❌|✅)\s*STOP\s*:\s*([\d\.]+)",
        text, re.DOTALL | re.IGNORECASE
    )
    if match_final_format:
        pair = match_final_format.group(1).strip()
        signal_type = "LONG" if "LONG" in match_final_format.group(2).upper() else "SHORT"
        entry = match_final_format.group(3).strip().replace(',', '')
        targets_block = match_final_format.group(4)
        stop_loss = match_final_format.group(5).strip().replace(',', '')
        targets = [t.replace(',', '') for t in re.findall(r"(?:✅|:)\s*([\d,.]+)", targets_block)]
        leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
        leverage = leverage_match.group(1).strip() if leverage_match else None
        return {"type": signal_type, "pair": pair, "entry": entry, "targets": targets, "stop_loss": stop_loss, "leverage": leverage}

    # Other various formats
    patterns = [
        # Format 1
        r"(\w+USDT)\s*(?:📉|↘️)\s*SHORT.*?ENTERY POINT 1\s*:\s*(.*?)(?=\s*⭐️\s*TARGET)(.*?)\❌\s*STOP\s*:\s*([\d\.]+)",
        # Format 2
        r"(\w+USDT)\s*↗️\s*LONG.*?ENTERY POINT 1\s*:\s*(.*?)(?=\s*⭐️\s*TARGET)(.*?)\❌\s*STOP\s*:\s*([\d\.]+)",
        # Format 3
        r"⚫️(.*?USDT)\s*🔴SELL.*?ENTRY:\s*([\d\.,]+).*?SL:\s*([\d\.,]+).*?TP1:\s*([\d\.,]+).*?TP2:\s*([\d\.,]+).*?TP3\s*:\s*([\d\.,]+)",
        # Format 4
        r"#(\w+/\w+)\s*⏩\s*(Long|Short).*?Entry:\s*([\d\.\s\-]+).*?Target:\s*([\d\.\s\-]+).*?StopLoss:\s*(\d+\.?\d*)",
        # Format 5 (New)
        r"(\w+USDT).*?(?:↗️|↘️)\s*(LONG|SHORT).*?ENTERY POINT\s*\d*\s*:\s*.*?(?:~|MARKET)\s*([\d\.]+).*?((?:⭐️TARGET\s*\d+\s*:\s*[\d\.]+\s*)+).*?❌\s*STOP\s*:\s*([\d\.]+)",
        # Format 6 (User Example 2)
        r"(?:🌹\s*)?#([A-Z0-9]+/[A-Z0-9]+)\s*⏩\s*(Long|Short).*?Entry:\s*([\d\.\s\-]+).*?Target:\s*([\d\.\s\-\s|]+).*?StopLoss:\s*([\d\.]+)"
    ]

    # Processing for formats 1 & 2
    for pattern in patterns[:2]:
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            signal_type = "SHORT" if "SHORT" in pattern else "LONG"
            pair = match.group(1).replace("USDT", " | USDT")
            entry = match.group(2).strip().replace(',', '')
            targets = [t.replace(',', '') for t in re.findall(r"⭐️\s*TARGET \d+\s*:\s*([\d,.]+)", match.group(3))]
            stop_loss = match.group(4).strip().replace(',', '')
            leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
            leverage = leverage_match.group(1).strip() if leverage_match else None
            return {"type": signal_type, "pair": pair, "entry": entry, "targets": targets, "stop_loss": stop_loss, "leverage": leverage}
    
    # Processing for format 3
    match = re.search(patterns[2], text, re.DOTALL | re.IGNORECASE)
    if match:
        pair = match.group(1).strip().replace("/", " | ")
        entry = match.group(2).replace(',', '')
        stop_loss = match.group(3).replace(',', '')
        targets = [match.group(i).replace(',', '') for i in range(4, 7)]
        leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
        leverage = leverage_match.group(1).strip() if leverage_match else None
        return {"type": "SHORT", "pair": pair, "entry": entry, "targets": targets, "stop_loss": stop_loss, "leverage": leverage}

    # Processing for format 4
    match = re.search(patterns[3], text, re.DOTALL | re.IGNORECASE)
    if match:
        signal_type = "LONG" if "LONG" in match.group(2).strip().upper() else "SHORT"
        pair = match.group(1).strip().replace("/", " | ")
        entry = match.group(3).strip().replace(',', '')
        targets = [t.strip().replace(',', '') for t in match.group(4).strip().split('-')]
        stop_loss = match.group(5).strip().replace(',', '')
        leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
        leverage = leverage_match.group(1).strip() if leverage_match else None
        return {"type": signal_type, "pair": pair, "entry": entry, "targets": targets, "stop_loss": stop_loss, "leverage": leverage}

    # Processing for format 5 (New)
    # Modified to capture "MARKET ~ ..." if present
    match = re.search(r"(\w+USDT).*?(?:↗️|↘️)\s*(LONG|SHORT).*?ENTERY POINT\s*\d*\s*:\s*(.*?)\n.*?((?:⭐️TARGET\s*\d+\s*:\s*[\d\.]+\s*)+).*?❌\s*STOP\s*:\s*([\d\.]+)", text, re.DOTALL | re.IGNORECASE)
    if match:
        pair = match.group(1).strip()
        signal_type = match.group(2).upper()
        entry = match.group(3).strip() # Capture full entry string, e.g., "MARKET ~ 1.459"
        targets_block = match.group(4)
        stop_loss = match.group(5).strip().replace(',', '')
        
        targets = re.findall(r"⭐️TARGET\s*\d+\s*:\s*([\d\.]+)", targets_block, re.IGNORECASE)
        cleaned_targets = [t.replace(',', '') for t in targets]
        
        leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
        leverage = leverage_match.group(1).strip() if leverage_match else None
        
        return {
            "type": signal_type,
            "pair": pair,
            "entry": entry,
            "targets": cleaned_targets,
            "stop_loss": stop_loss,
            "leverage": leverage
        }

    # Processing for Format 6 (User Example 2)
    match = re.search(patterns[5], text, re.DOTALL | re.IGNORECASE)
    if match:
        signal_type = "LONG" if "LONG" in match.group(2).strip().upper() else "SHORT"
        pair = match.group(1).strip().replace("/", " | ")
        entry = match.group(3).strip().replace(',', '')
        
        # Split targets which might be separated by - or space or |
        targets_raw = match.group(4).strip()
        targets = re.split(r"[\s\-\|]+", targets_raw)
        cleaned_targets = [t.strip().replace(',', '') for t in targets if t.strip()]
        
        stop_loss = match.group(5).strip().replace(',', '')
        
        leverage_match = re.search(r"(?:LEV|Leverage)\s*:\s*(.*)", text, re.IGNORECASE)
        leverage = leverage_match.group(1).strip() if leverage_match else None
        
        return {
            "type": signal_type,
            "pair": pair,
            "entry": entry,
            "targets": cleaned_targets,
            "stop_loss": stop_loss,
            "leverage": leverage
        }
        
    return None
