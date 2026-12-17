// GoldenNote - Inspect one UTF-8 chart using the game's parser.
// Copyright (C) 2026 GoldenNote contributors
// SPDX-License-Identifier: GPL-3.0-or-later
#include "karaoke/chart.hpp"
#include "karaoke/fingerprint.hpp"

#include <iostream>
#include <iterator>

int main()
{
    const std::string bytes(std::istreambuf_iterator<char>{std::cin}, {});
    const auto chart = karaoke::parse_chart(bytes);
    for (const auto &diagnostic : chart.diagnostics)
    {
        if (diagnostic.severity != karaoke::Severity::Info)
        {
            std::cerr << "line " << diagnostic.line << ": " << diagnostic.message << '\n';
            return 1;
        }
    }
    if (chart.artist.empty() || chart.title.empty() || chart.youtube_id.empty() ||
        !chart.bpm || *chart.bpm <= 0 || chart.decoded_from != "UTF-8")
    {
        std::cerr << "Check #ARTIST, #TITLE, #VIDEO, positive #BPM and UTF-8 encoding\n";
        return 1;
    }
    int expected_voice = 1;
    for (const auto &track : chart.tracks)
    {
        if (track.voice != expected_voice++ || track.voice > 2)
        {
            std::cerr << "Use P1 for solo or P1 and P2 for duet\n";
            return 1;
        }
        bool scored = false;
        int end = 0;
        for (const auto &line : track.lines)
        {
            for (const auto &note : line.notes)
            {
                if (note.start_beat < end)
                {
                    std::cerr << "line " << note.source_line << ": overlapping notes\n";
                    return 1;
                }
                end = note.end_beat();
                scored |= note.type != karaoke::NoteType::Freestyle;
            }
        }
        if (!scored)
        {
            std::cerr << "Each voice needs a scored note\n";
            return 1;
        }
    }
    // The caller rejects tabs and other control characters before parsing.
    std::cout << chart.artist << '\t' << chart.title << '\t' << chart.language << '\t'
              << chart.year.value_or(0) << '\t' << chart.youtube_id << '\t' << chart.is_duet()
              << '\t' << karaoke::chart_fingerprint(chart) << '\t' << karaoke::kFingerprintVersion
              << '\n';
}
