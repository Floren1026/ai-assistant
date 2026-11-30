param([ValidateSet('listen','speak')][string]$Mode)
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
try {
    Add-Type -AssemblyName System.Speech
    if ($Mode -eq 'listen') {
        $recognizer = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |
            Where-Object { $_.Culture.Name -eq 'zh-CN' } | Select-Object -First 1
        if (!$recognizer) { throw 'No zh-CN desktop speech recognizer is installed.' }
        $engine = New-Object System.Speech.Recognition.SpeechRecognitionEngine -ArgumentList $recognizer
        try {
            $engine.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
            $engine.SetInputToDefaultAudioDevice()
            $result = $engine.Recognize([TimeSpan]::FromSeconds(8))
            if ($result) { [Console]::WriteLine($result.Text) }
        } finally { $engine.Dispose() }
    } else {
        $speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
        try {
            $voice = $speaker.GetInstalledVoices() |
                Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'zh-CN' } |
                Select-Object -First 1
            if (!$voice) { throw 'No zh-CN desktop speech voice is installed.' }
            $speaker.SelectVoice($voice.VoiceInfo.Name)
            $speaker.Speak([Console]::In.ReadToEnd())
        } finally { $speaker.Dispose() }
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
