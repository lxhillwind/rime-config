-- 改动自 https://github.com/HowcanoeWang/rime-lua-aux-code
--
-- ./origin-aux_code 包含了其原本的代码和版权信息.

local AuxFilter = {}

-- local log = require 'log'
-- log.outfile = "/tmp/aux_code.log"

function AuxFilter.init(env)
    -- log.info("** AuxCode filter", env.name_space)
    local config = env.engine.schema.config
    local opt = {}
    opt.phrase = config:get_bool('aux_code/phrase')
    opt.filter = config:get_bool('aux_code/filter')
    opt.file = config:get_string('aux_code/file')
    if opt.phrase == nil then opt.phrase = true end
    if opt.filter == nil then opt.filter = true end

    AuxFilter.opt = opt
    AuxFilter.aux_code, AuxFilter.code_map, AuxFilter.hints = AuxFilter.readAuxTxt(opt.file)
end

----------------
-- 閱讀輔碼文件 --
----------------
function AuxFilter.readAuxTxt(txtpath)
    -- log.info("** AuxCode filter", 'read Aux code txt:', txtpath)

    local userPath = rime_api.get_user_data_dir() .. "/lua/"
    local fileAbsolutePath = userPath .. txtpath
    local file = io.open(fileAbsolutePath, "r")
    local auxCodes = {}
    local codeMap = {}
    if not file then
        error("Unable to open auxiliary code file.")
        return auxCodes, codeMap
    end

    for line in file:lines() do
        line = line:match("[^\r\n]+") -- 去掉換行符，不然 value 是帶著 \n 的
        local code, seq, ch = line:match("([a-z]+),([0-9]+)=(.+)")
        if code and seq and ch then
            if AuxFilter.opt.filter then
                if code:len() >= 3 and code:len() <= 4 then
                    local i = code:sub(3, 3)
                    if not auxCodes[ch] then
                        auxCodes[ch] = ''
                    end
                    auxCodes[ch] = auxCodes[ch] .. i
                end
            end
            -- if AuxFilter.opt.phrase then
            -- 为了让 script_translator 的输出是排序的, 这个总是需要读取.
            if true then
                if not codeMap[code] then
                    codeMap[code] = {}
                end
                seq = tonumber(seq)
                codeMap[code][seq] = ch
            end
        end
    end
    file:close()
    -- 確認 code 能打印出來
    -- for key, value in pairs(AuxFilter.aux_code) do
    --     log.info(key, table.concat(value, ','))
    -- end

    local hints = {}
    local stem = fileAbsolutePath:match("^(.*)%.ini$")
    local data = stem and io.open(stem .. ".tsv", "r")
    if data then
        for line in data:lines() do
            local char, keys, hint = line:match("^([^\t]+)\t([a-z]+)\t([a-z/]+)\r?$")
            if char and utf8.len(char) == 1 then
                if AuxFilter.opt.filter then auxCodes[char] = keys end
                hints[char] = hint
            end
        end
        data:close()
    end

    return auxCodes, codeMap, hints
end

local function remainingHint(cand, inputCode, hint, fixed_codes, caret)
    local code = inputCode:sub(cand.start + 1, cand._end)
    if caret and caret > cand._end then
        local active = inputCode:sub(cand.start + 1, caret)
        if active:match("^[a-z][a-z]_[a-z]?[a-z]?$") then
            code = active
        end
    end
    local sound, typed = code:match("^([a-z][a-z])_?([a-z]*)'?$")
    if not sound then return "" end
    local codes, seen = {}, {}
    for shape in hint:gmatch("[a-z]+") do
        if #shape > #typed and shape:sub(1, #typed) == typed then
            local usable = shape
            if fixed_codes and #shape == 2 then
                usable = shape:sub(1, 1)
                local matches = fixed_codes[sound .. shape]
                if matches then
                    for _, char in pairs(matches) do
                        if char == cand.text then
                            usable = shape
                            break
                        end
                    end
                end
            end
            local remaining = usable:sub(#typed + 1)
            if remaining ~= "" and not seen[remaining] then
                seen[remaining] = true
                table.insert(codes, remaining)
            end
        end
    end
    return table.concat(codes, "/")
end

------------------
-- filter 主函數 --
------------------
function AuxFilter.func(input, env)
    local context = env.engine.context
    local inputCode = context.input

    local composing_with_shape = inputCode:find('_', 1, true)
    local fixed_codes = not composing_with_shape and AuxFilter.code_map or nil
    local caret = composing_with_shape and context.caret_pos or nil
    local emit = yield
    local function yield(cand)
        local hint = AuxFilter.hints[cand.text]
        if hint then
            hint = remainingHint(cand, inputCode, hint, fixed_codes, caret)
        end
        if hint and hint ~= "" then
            local comment = cand.comment
            if comment and comment ~= "" then hint = comment .. " " .. hint end
            cand = ShadowCandidate(cand, cand.type, cand.text, hint)
        end
        emit(cand)
    end

    -- 进入造词模式时, 让候选字总是按照指定排序.
    if composing_with_shape then
        local insertBefore = {}
        local insertAfter = {}
        local preedit = nil
        local insertOrder = {}
        local stopProcessing = false
        local function yieldOrdered()
            -- 四码从第 2 位编号, 排序后再输出才能保留跳号的候选.
            table.sort(insertBefore, function(a, b)
                return insertOrder[a.text] < insertOrder[b.text]
            end)
            for _, candidate in ipairs(insertBefore) do yield(candidate) end
            for _, candidate in ipairs(insertAfter) do yield(candidate) end
        end
        for cand in input:iter() do
            if stopProcessing then
                yield(cand)
            else
                if preedit == nil and utf8.len(cand.text) == 1 then
                    preedit = cand.preedit
                    preedit = preedit:gsub('_', '')
                    local Map = AuxFilter.code_map[preedit]
                    if Map then
                        for k, v in pairs(Map) do
                            insertOrder[v] = k
                        end
                    end
                end
                if utf8.len(cand.text) == 1 then
                    if insertOrder[cand.text] then
                        table.insert(insertBefore, cand)
                    else
                        table.insert(insertAfter, cand)
                    end
                else
                    yieldOrdered()
                    insertBefore = {}
                    insertAfter = {}
                    yield(cand)
                    stopProcessing = true
                end
            end
        end
        yieldOrdered()

        return
    end

    local phraseMap = nil

    -- 处理 "自定义短语"
    if AuxFilter.opt.phrase then
        phraseMap = AuxFilter.code_map[inputCode]
    end
    if phraseMap then
        local keys = {}
        for i in pairs(phraseMap) do
            table.insert(keys, i)
        end
        table.sort(keys)

        local counter = 0
        for cand in input:iter() do
            counter = counter + 1
            while phraseMap[counter] do
                yield(Candidate('user_phrase', 0, #inputCode, phraseMap[counter], ''))
                table.remove(keys, 1)
                counter = counter + 1
            end
            yield(cand)
        end
        -- 如果输入法产生的候选词不够, 就会产生空洞;
        -- 直接将剩下的自定义短语按照顺序生成 Candidate.
        if #keys > 0 then
            for _, i in ipairs(keys) do  -- 使用 ipairs, 确保顺序.
                yield(Candidate('user_phrase', 0, #inputCode, phraseMap[i], ''))
            end
        end

        return
    end

    -- 调整长度为3的候选次序; 三字词先于二字词.
    if #inputCode == 3 then
        local cand_pre = {}
        -- 随便选了一个数, 用于控制迭代的数量.
        local counter = 100
        for cand in input:iter() do
            if cand.start == 0 and cand._end == #inputCode and utf8.len(cand.text) == 1 then
                yield(cand)
            else
                counter = counter - 1
                if counter > 0 then
                    if utf8.len(cand.text) == 3 then
                        yield(cand)
                    else
                        table.insert(cand_pre, cand)
                    end
                else
                    if counter == 0 then
                        for _, i in ipairs(cand_pre) do
                            yield(i)
                        end
                        cand_pre = {}
                    end
                    yield(cand)
                end
            end
        end
        if #cand_pre > 0 then
            for _, i in ipairs(cand_pre) do
                yield(i)
            end
        end

        return
    end

    -- 调整长度为4的候选次序; 词组优先. (仅当未使用 "自定义短语" 时)
    -- INI 从第 1 位排单字时, 该编码无需给词组让位.
    local singleOrder = AuxFilter.code_map[inputCode]
    if not AuxFilter.opt.phrase and #inputCode == 4 and not (singleOrder and singleOrder[1]) then
        local candSingle = {}
        local check = true
        for cand in input:iter() do
            if check then
                if cand.start == 0 and cand._end == #inputCode and utf8.len(cand.text) == 1 then
                    table.insert(candSingle, cand)
                else
                    check = false
                    local reOrder = cand.start == 0 and cand._end == #inputCode and utf8.len(cand.text) == 2
                    if reOrder then yield(cand) end
                    for _, i in ipairs(candSingle) do
                        yield(i)
                    end
                    if not reOrder then yield(cand) end
                end
            else
                yield(cand)
            end
        end
        if check then
            -- 候选项只有全匹配单字的话, 会进入这个分支.
            check = false
            for _, i in ipairs(candSingle) do
                yield(i)
            end
        end

        return
    end

    -- 输入长度为大于4且小于10的奇数时 (对应2-4字词语), 进行辅助码筛选.
    if AuxFilter.opt.filter and (
        (#inputCode > 4 and #inputCode < 10 and #inputCode % 2 == 1)
        ) then
        local insertLater = {}
        local lastChar = inputCode:sub(#inputCode, #inputCode)
        local hasMatched = false
        local counter = 0
        for cand in input:iter() do
            counter = counter + 1
            local found = false
            local testThis = cand.start == 0 and (
            -- 最后一位是前边的辅助码, 或者是最后一个字的辅助码 (*不参与组词*);
            -- 例如, vi'dc'u -> 知道u (x+1=y) / vi'dc'z -> 知道 (x=y);
            cand._end + 1 == #inputCode
            )

            if testThis then
                for _, codePoint in utf8.codes(cand.text) do
                    if not found then
                        local char = utf8.char(codePoint)
                        local charAuxCodes = AuxFilter.aux_code[char] -- 每個字的輔助碼組
                        if charAuxCodes and charAuxCodes:find(lastChar, 1, true) then -- 輔助碼存在
                            found = true
                            -- log.error(inputCode .. ' => ' .. cand.text)
                            yield(Candidate(cand.type, cand.start, cand._end + 1, cand.text, ''))
                            hasMatched = true
                        end
                    end
                end
            else
                if hasMatched and counter >= 10 then
                    return
                end
            end

            if not hasMatched and not found then
                table.insert(insertLater, cand)
            end
        end

        if not hasMatched then
            for _, cand in ipairs(insertLater) do
                yield(cand)
            end
        end

        return
    end

    -- 所有条件都没有匹配上: 直接 yield.
    for cand in input:iter() do
        yield(cand)
    end
end

function AuxFilter.fini(env)
    -- env.notifier:disconnect()
end

return AuxFilter
