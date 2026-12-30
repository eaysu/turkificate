"""turkificate test suite. Run with: pytest"""

import pytest

import turkificate
from turkificate import TurkishNormalizer
from turkificate.numbers import integer_to_words, integer_to_ordinal, read_number


class TestNumberEngine:
    def test_cardinals(self):
        assert integer_to_words(0) == "sıfır"
        assert integer_to_words(100) == "yüz"
        assert integer_to_words(1000) == "bin"
        assert integer_to_words(2000) == "iki bin"
        assert integer_to_words(1_000_000) == "bir milyon"
        assert integer_to_words(1234567) == (
            "bir milyon iki yüz otuz dört bin beş yüz altmış yedi"
        )
        assert integer_to_words(-5) == "eksi beş"

    def test_ordinals(self):
        assert integer_to_ordinal(1) == "birinci"
        assert integer_to_ordinal(4) == "dördüncü"   # consonant softening
        assert integer_to_ordinal(2) == "ikinci"     # vowel-ending stem
        assert integer_to_ordinal(100) == "yüzüncü"

    def test_decimals(self):
        assert read_number("3,14") == "üç virgül on dört"
        assert read_number("3,05") == "üç virgül sıfır beş"
        assert read_number("1.234,5") == "bin iki yüz otuz dört virgül beş"


class TestNormalizers:
    def test_dates(self):
        assert turkificate.normalize_dates("15.03.2024") == (
            "on beş Mart iki bin yirmi dört"
        )

    def test_invalid_date_untouched(self):
        assert turkificate.normalize_dates("32.03.2024") == "32.03.2024"

    def test_calendar_invalid_dates_are_untouched_in_full_pipeline(self):
        assert turkificate.normalize("31.04.2026") == "31.04.2026"
        assert turkificate.normalize("29.02.2025") == "29.02.2025"
        assert turkificate.normalize("2025-02-29") == "2025-02-29"
        assert turkificate.normalize("29.02.2024") == "yirmi dokuz Şubat iki bin yirmi dört"

    def test_percent_before_number(self):
        assert turkificate.normalize_percent("%50") == "yüzde elli"

    def test_currency(self):
        assert turkificate.normalize_currency("100 TL") == "yüz lira"
        assert turkificate.normalize_currency("$50") == "elli dolar"

    def test_units(self):
        assert turkificate.normalize("42 km") == "kırk iki kilometre"
        # the 'm' inside "milyon" must not be mistaken for the metre unit
        assert turkificate.normalize("3 milyon") == "üç milyon"

    def test_abbreviations(self):
        assert turkificate.normalize_abbreviations("Dr. Ahmet") == "doktor Ahmet"

    def test_urls(self):
        assert turkificate.normalize_urls("https://firma.com/detay") == (
            "firma nokta com bölü detay"
        )

    def test_ordinals_apostrophe(self):
        assert turkificate.normalize_ordinals("5'inci") == "beşinci"

    def test_phones(self):
        expected = "sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi"
        assert turkificate.normalize_phones("0532 123 45 67") == expected
        assert turkificate.normalize_phones("+90 (532) 123-45-67") == expected
        assert turkificate.normalize_phones("0090 532 123 45 67") == expected
        assert turkificate.normalize_phones("0212 555 12 34") == (
            "sıfır iki yüz on iki beş yüz elli beş on iki otuz dört"
        )

    def test_invalid_phone_untouched(self):
        assert turkificate.normalize_phones("1234567890") == "1234567890"

    def test_turkish_ids(self):
        assert turkificate.normalize_turkish_ids("10000000146") == (
            "bir sıfır sıfır sıfır sıfır sıfır sıfır sıfır bir dört altı"
        )
        assert turkificate.normalize_turkish_ids("100 000 001 46") == (
            "bir sıfır sıfır sıfır sıfır sıfır sıfır sıfır bir dört altı"
        )

    def test_invalid_turkish_id_untouched(self):
        assert turkificate.normalize_turkish_ids("12345678901") == "12345678901"

    def test_companies(self):
        assert turkificate.normalize_companies("Turkcell ve Vodafone") == (
            "türksel ve vodafon"
        )
        assert turkificate.normalize_companies("Garanti BBVA") == (
            "Garanti bebevea"
        )
        assert turkificate.normalize_companies("Google, Apple ve Microsoft") == (
            "gugıl, epıl ve maykrosoft"
        )
        assert turkificate.normalize_companies("YouTube, Spotify ve Netflix") == (
            "yu tub, spotifay ve netfliks"
        )
        assert turkificate.normalize_companies("Burger King, Media Markt ve HP") == (
            "börgır king, medya markt ve eyç pi"
        )

    def test_companies_are_case_insensitive(self):
        assert turkificate.normalize_companies("TURKCELL, vodafone") == (
            "türksel, vodafon"
        )
        assert turkificate.normalize_companies("OPENAI ve github") == (
            "opın ey ay ve git hab"
        )

    def test_technology_terms(self):
        assert turkificate.normalize_technology_terms("AI, LLM, API ve GraphQL") == (
            "eay, el el em, ey pi ay ve graf kyu el"
        )
        assert turkificate.normalize_technology_terms("AGI") == "ey ci ay"
        assert turkificate.normalize_technology_terms("FP16, T5 ve K8s") == (
            "ef pi on altı, ti fayv ve key eyt es"
        )
        assert turkificate.normalize_technology_terms("5G") == "beş ge"
        assert turkificate.normalize_technology_terms("Docker") == "dokır"

    def test_technology_terms_do_not_match_inside_words(self):
        assert turkificate.normalize_technology_terms("PLAIN") == "PLAIN"

    def test_custom_lexicon_overrides_bundled_pronunciations(self):
        normalizer = TurkishNormalizer(lexicon={"OpenAI": "open ey ay", "Acme Labs": "ekmi lebs"})
        assert normalizer.normalize("OpenAI ve Acme Labs") == "open ey ay ve ekmi lebs"
        assert turkificate.normalize_with_lexicon("OpenAI", {"OpenAI": "open ey ay"}) == "open ey ay"

    def test_custom_lexicon_is_selected_with_explicit_features(self):
        normalizer = TurkishNormalizer(features=["numbers"], lexicon={"kod": "şifre"})
        assert normalizer.normalize("kod 2") == "şifre iki"
        with pytest.raises(TypeError):
            TurkishNormalizer(lexicon=[("kod", "şifre")])


class TestPipeline:
    def test_feature_selection_isolation(self):
        tn = TurkishNormalizer(features=["times"])
        out = tn.normalize("14:30 ve %50")
        assert "on dört otuz" in out
        assert "%50" in out          # percent not selected -> untouched

    def test_companies_can_be_selected_or_left_out(self):
        assert TurkishNormalizer(features=["companies"]).normalize("Turkcell 100 TL") == (
            "türksel 100 TL"
        )
        assert TurkishNormalizer(features=["currency"]).normalize("Turkcell 100 TL") == (
            "Turkcell yüz lira"
        )

    def test_technology_terms_can_be_selected_or_left_out(self):
        assert TurkishNormalizer(features=["technology_terms"]).normalize("GPT ve 2") == (
            "ci pi ti ve 2"
        )
        assert TurkishNormalizer(features=["numbers"]).normalize("GPT ve 2") == (
            "GPT ve iki"
        )

    def test_all_keyword(self):
        assert TurkishNormalizer(features="all").normalize("%50") == "yüzde elli"
        assert TurkishNormalizer(features=["all"]).normalize("%50") == "yüzde elli"
        assert TurkishNormalizer(features=turkificate.ALL).normalize("%50") == "yüzde elli"

    def test_full_pipeline(self):
        out = turkificate.normalize("Dr. Ali 01.01.2024'te 100 TL ödedi.")
        assert out == "doktor Ali bir Ocak iki bin yirmi dörtte yüz lira ödedi."

    def test_full_pipeline_handles_phones_and_turkish_ids_before_numbers(self):
        out = turkificate.normalize("Tel: 0532 123 45 67, TC: 10000000146")
        assert out == (
            "Tel: sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi, "
            "TC: bir sıfır sıfır sıfır sıfır sıfır sıfır sıfır bir dört altı"
        )

    def test_full_pipeline_handles_companies(self):
        out = turkificate.normalize("Turkcell, Vodafone ve Garanti BBVA")
        assert out == "türksel, vodafon ve Garanti bebevea"

    def test_full_pipeline_handles_technology_terms_before_numbers(self):
        out = turkificate.normalize("GPT, FP16 ve K8s 2024")
        assert out == "ci pi ti, ef pi on altı ve key eyt es iki bin yirmi dört"

    def test_full_pipeline_handles_5g_before_units(self):
        assert turkificate.normalize("Turkcell 5G") == "türksel beş ge"

    def test_main_function_and_alias(self):
        text = "3 elma"
        assert turkificate.turkificate(text) == "üç elma"
        assert turkificate.turkificate(text) == turkificate.normalize(text)

    def test_unknown_feature_raises(self):
        with pytest.raises(ValueError):
            TurkishNormalizer(features=["no_such_concept"])


class TestAdvancedNormalization:
    def test_productive_suffix_harmony(self):
        assert turkificate.normalize("5'te") == "beşte"
        assert turkificate.normalize("01.01.2026'da") == "bir Ocak iki bin yirmi altıda"
        assert turkificate.normalize("09:30'da") == "dokuz otuzda"
        assert turkificate.normalize("5 kg'dan") == "beş kilogramdan"
        assert turkificate.normalize("%12,5'lik") == "yüzde on iki virgül beşlik"

    def test_number_suffix_regression_matrix(self):
        normalizer = TurkishNormalizer(features=["numbers"])
        expected = {
            "4'ü": "dördü",
            "4'e": "dörde",
            "4'te": "dörtte",
            "4'ten": "dörtten",
            "4'ün": "dördün",
            "3'ü": "üçü",
            "5'lik": "beşlik",
        }
        for source, spoken in expected.items():
            assert normalizer.normalize(source) == spoken

    def test_currency_minor_units_and_suffixes(self):
        assert turkificate.normalize("5 TL'lik") == "beş liralık"
        assert turkificate.normalize("3,99 TL'ye") == "üç lira doksan dokuz kuruşa"
        assert turkificate.normalize("$1,25") == "bir dolar yirmi beş sent"

    def test_iso_dates_fractions_and_ranges(self):
        assert turkificate.normalize("2026-01-01'de") == "bir Ocak iki bin yirmi altıda"
        assert turkificate.normalize("nüfusun 2/3'ü") == "nüfusun iki bölü üçü"
        assert turkificate.normalize("10-15 yaş") == "on tire on beş yaş"

    def test_contextual_roman_numerals(self):
        assert turkificate.normalize("IV. Murat") == "dördüncü Murat"
        assert turkificate.normalize("XXI. yüzyıl") == "yirmi birinci yüzyıl"
        assert turkificate.normalize("IV vitamin") == "IV vitamin"

    def test_roman_century_with_suffixes(self):
        # the century word takes Turkish case endings and plural; the Roman numeral before it must still be read
        n = turkificate.normalize
        assert n("XX. yüzyılda yaşadı.") == "yirminci yüzyılda yaşadı."
        assert n("XX. yüzyılın başlarında") == "yirminci yüzyılın başlarında"
        assert n("XX. yüzyıla kadar") == "yirminci yüzyıla kadar"
        assert n("XIX. yüzyıllarda") == "on dokuzuncu yüzyıllarda"
        assert n("XXI. yüzyıldır") == "yirmi birinci yüzyıldır"
        assert n("XX. YÜZYIL") == "yirminci YÜZYIL"
        assert n("XX. Yüzyılda") == "yirminci Yüzyılda"

    def test_roman_century_spacing_variants(self):
        n = turkificate.normalize
        assert n("XX.yüzyıl") == "yirminci yüzyıl"        # period glued to the word
        assert n("XX yüzyıl") == "yirminci yüzyıl"        # no period at all
        assert n("XX yüzyılda") == "yirminci yüzyılda"
        assert n("xx. yüzyıl") == "yirminci yüzyıl"       # lower case, with the period
        assert n("xıx. yüzyılda") == "on dokuzuncu yüzyılda"  # typed with a Turkish dotless ı
        assert n("XX. yy") == "yirminci yy"               # same as "20. yy"

    def test_roman_century_chains(self):
        n = turkificate.normalize
        assert n("XIX. ve XX. yüzyıllarda") == "on dokuzuncu ve yirminci yüzyıllarda"
        assert n("XVIII. veya XIX. yüzyıl") == "on sekizinci veya on dokuzuncu yüzyıl"

    def test_roman_ordinal_suffix(self):
        n = turkificate.normalize
        assert n("XX'nci yüzyıl") == "yirminci yüzyıl"
        assert n("XX'inci yüzyıl") == "yirminci yüzyıl"
        assert n("IV'üncü Murat") == "dördüncü Murat"
        assert n("XXI’inci yüzyılda") == "yirmi birinci yüzyılda"

    def test_roman_numerals_that_are_not_ordinals_stay(self):
        n = turkificate.normalize
        assert n("IV vitamin") == "IV vitamin"
        assert n("IIV. yüzyıl") == "IIV. yüzyıl"          # not a canonical Roman numeral
        assert n("mix yüzyıl") == "mix yüzyıl"            # lower case needs the period and must be a small number
        assert n("ml. yüzyıl") == "ml. yüzyıl"            # 1050 is not a century
        assert n("MXX yüzyıl hakkında") == "MXX yüzyıl hakkında"   # 1020: more than a century number
        assert n("DNA yüzyıl") == "DNA yüzyıl"
        assert n("20. yüzyıl") == "yirminci yüzyıl"       # digits keep working

    def test_valid_turkish_iban(self):
        iban = "TR330006100519786457841326"
        assert turkificate.normalize_ibans(iban) == (
            "te re üç üç sıfır sıfır sıfır altı bir sıfır sıfır beş bir dokuz yedi "
            "sekiz altı dört beş yedi sekiz dört bir üç iki altı"
        )
        assert turkificate.normalize_ibans("TR330006100519786457841327") == "TR330006100519786457841327"

    def test_detailed_ambiguity_policies(self):
        normalizer = TurkishNormalizer()
        eager = normalizer.normalize_detailed("Sürüm 1.234 hazır.")
        assert eager.text == "Sürüm bin iki yüz otuz dört hazır."
        assert not eager.complete and eager.issues[0].start == 6

        preserved = normalizer.normalize_detailed(
            "Sürüm 1.234 hazır.", ambiguity_policy="preserve"
        )
        assert preserved.text == "Sürüm 1.234 hazır."
        assert not preserved.complete

        with pytest.raises(turkificate.NormalizationAmbiguityError):
            normalizer.normalize_detailed("Sürüm 1.234 hazır.", ambiguity_policy="reject")
        with pytest.raises(ValueError):
            normalizer.normalize_detailed("1", ambiguity_policy="unknown")


class TestASRMode:
    """ASR mode: spoken -> written, the reverse of turkificate()."""

    def test_decimals(self):
        assert turkificate.asr("bir virgül yirmi sekiz saniye") == "1,28 saniye"
        assert turkificate.asr("bin dört yüz doksan dokuz virgül elli liralık") == "1499,50 liralık"
        assert turkificate.asr("sıfır virgül beş") == "0,5"
        assert turkificate.asr("bir virgül beş milyon lira") == "1,5 milyon lira"

    def test_bir_as_a_word_stays(self):
        assert turkificate.asr("ben bir virgül koydum") == "Ben bir virgül koydum"
        assert turkificate.asr("bir şey söyleyeceğim", case=False) == "bir şey söyleyeceğim"

    def test_percent_time_and_names(self):
        assert turkificate.asr("yüzde on beş indirim") == "%15 indirim"
        assert turkificate.asr("saat dokuz kırk beşte ankarada buluşalım") == "Saat 9.45'te Ankara'da buluşalım"

    def test_email_keeps_lowercase(self):
        assert turkificate.asr("burak nokta çelik at gmail nokta com") == "burak.celik@gmail.com"

    def test_case_off(self):
        assert turkificate.asr("iki bin yirmi dört yılında", case=False) == "2024 yılında"

    def test_empty(self):
        assert turkificate.asr("") == ""
        assert turkificate.asr("   ") == ""

    def test_digits_scoring_form(self):
        assert turkificate.asr_digits("doksan yüz yirmi üç") == "9 0 1 2 3"
        assert turkificate.asr_digits("dokuz sıfır bir iki üç") == "9 0 1 2 3"

    def test_alias(self):
        assert turkificate.inverse_normalize is turkificate.asr

    @pytest.mark.parametrize("written", [
        "1,28", "1499,50", "999,90", "0,5", "3,14", "2,05", "15453,82", "42", "1995", "250", "%15", "%12,5",
    ])
    def test_round_trip(self, written):
        assert turkificate.asr(turkificate.turkificate(written), case=False) == written


class TestASRModeRules:
    """Every concept turkificate reads aloud, read back; and the everyday words that must stay words."""

    @pytest.mark.parametrize("spoken,written", [
        # lone bir / on / yüz / bin where the context makes them numbers
        ("on virgül yetmiş beş", "10,75"),
        ("on tire on beş kişi", "10-15 kişi"),
        ("yüzde yüz eminim", "%100 eminim"),
        ("bir ocak iki bin yirmi beşte", "1 ocak 2025'te"),
        ("on kilogram", "10 kilogram"),
        ("on ay", "10 ay"),
        # ranges, fractions, arithmetic, negatives
        ("iki bin yirmi tire iki bin yirmi dört arası", "2020-2024 arası"),
        ("üç bölü dört", "3/4"),
        ("on dört bölü üç yani bina", "14/3 yani bina"),
        ("beş artı üç eşittir sekiz", "5 + 3 = 8"),
        ("beş eksi üç eşittir iki", "5 - 3 = 2"),
        ("eksi on derece", "-10 derece"),
        # ordinals: 10 and up as digits, 1-9 stay words
        ("yirminci yüzyıl", "20. yüzyıl"),
        ("yirmi birinci yüzyılda", "21. yüzyılda"),
        ("anayasanın seksen dördüncü maddesi", "anayasanın 84. maddesi"),
        ("onuncu kattayım", "10. kattayım"),
        ("birinci sıra", "birinci sıra"),
        ("ikinci el araba", "ikinci el araba"),
        # percentages with a suffix
        ("yüzde üçlük", "%3'lük"),
        ("yüzde yirmi beşlik indirim", "%25'lik indirim"),
        ("zulmün yüzde beşi yüzde onu", "zulmün %5'i %10'u"),
        # big numbers
        ("iki milyar beş yüz milyon lira", "2,5 milyar lira"),
        ("on iki milyar üç yüz kırk beş milyon altı yüz yetmiş sekiz bin dokuz yüz bir", "12345678901"),
        ("iki buçuk milyon", "2,5 milyon"),
        # IBAN, addresses, brands
        ("te re otuz üç sıfır sıfır sıfır altı bir sıfır sıfır beş bir dokuz yedi sekiz altı dört beş yedi sekiz dört bir üç iki altı",
         "TR33 0006 1005 1978 6457 8413 26"),
        ("dabıl yu dabıl yu dabıl yu nokta gugıl nokta com nokta tr", "www.google.com.tr"),
        ("burak nokta çelik et ci meyl nokta com", "burak.celik@gmail.com"),
        ("vatsaptan yaz bana", "WhatsApp'tan yaz bana"),
        ("türkseli aradım", "Turkcell'i aradım"),
        ("yu es bi bellek", "USB bellek"),
        ("beş ge", "5G"),
    ])
    def test_reads_back(self, spoken, written):
        assert turkificate.asr(spoken, case=False) == written

    @pytest.mark.parametrize("text", [
        "yüz yüze görüştük",               # not '100 100'e'
        "dünyanın dört bir yanında",
        "üç beş kişi geldi",              # approximate numbers are written as words
        "bir iki gün sonra",
        "beş on dakika",
        "bir bir anlattı",
        "yedi düvel",
        "ben bir virgül koydum",
        "bir şey söyleyeceğim",
        "senin benim yahu ben ne",         # 'yahu' is not Yahoo
        "çanta boş kaldı",                 # 'boş' is not Bosch
        "eve git",                         # 'git' is not Git
        "bi ay sonra gel",
        "yüzüstü bıraktı",
    ])
    def test_everyday_words_stay(self, text):
        assert turkificate.asr(text, case=False) == text


class TestSpokenSuffixes:
    """TTS: a suffix after a number is read with the number, never with its apostrophe (0.3.1)."""

    @pytest.mark.parametrize("written,spoken", [
        ("ayın 10'unda", "ayın onunda"),
        ("1990'larda", "bin dokuz yüz doksanlarda"),
        ("1800'lerde", "bin sekiz yüzlerde"),
        ("2000'li yıllar", "iki binli yıllar"),
        ("60'lı yıllar", "altmışlı yıllar"),
        ("10-15'inde", "on tire on beşinde"),
        ("4'ünde", "dördünde"),
        ("3'ünde", "üçünde"),
        ("40'ında", "kırkında"),
        ("40'a", "kırka"),            # a numeral k does not soften (was 'kırğa')
        ("40'ı", "kırkı"),
        ("100'lerce", "yüzlerce"),
        ("5 TL'yle", "beş lirayla"),  # re-harmonised to the word that is read
    ])
    def test_suffix(self, written, spoken):
        assert turkificate.turkificate(written) == spoken

    def test_percent_range(self):
        assert turkificate.turkificate("%10-20 arası") == "yüzde on tire yirmi arası"
        assert turkificate.turkificate("%10-%20'lik") == "yüzde on tire yirmilik"

    def test_www_is_read(self):
        assert turkificate.turkificate("www.google.com") == "dabıl yu dabıl yu dabıl yu nokta gugıl nokta com"
        assert turkificate.turkificate("https://www.example.com.tr/abc") == (
            "dabıl yu dabıl yu dabıl yu nokta example nokta com nokta tr bölü abc")
        assert turkificate.turkificate("https://example.com") == "example nokta com"

    def test_speed_units(self):
        assert turkificate.turkificate("60 km/s") == "altmış kilometre bölü saniye"
        assert turkificate.turkificate("100 km/sa") == "yüz kilometre bölü saat"

    @pytest.mark.parametrize("written", [
        "%10-20 arası", "www.google.com", "1990'larda", "1800'lerde", "2000'li yıllar", "60'lı yıllar", "10-15'inde",
    ])
    def test_round_trip(self, written):
        assert turkificate.asr(turkificate.turkificate(written), case=False) == written


class TestClockBeforeNumber:
    def test_suffixed_time_then_number(self):
        assert turkificate.asr("bugün saat dokuz kırk beşte bin iki yüz kırk yedi lira ödedik", case=False) == (
            "bugün saat 9.45'te 1247 lira ödedik")

    def test_unsuffixed_time_before_number_stays(self):
        # 'saat 9 45 12' may be a number being read out: left as it is
        assert turkificate.asr("saat dokuz kırk beş on iki", case=False) == "saat 9 45 12"


class TestTTSFixes032:
    def test_ar_ge(self):
        assert turkificate.turkificate("AR-GE projesi") == "ar ge projesi"
        assert turkificate.turkificate("Ar-Ge merkezi") == "ar ge merkezi"
        assert turkificate.turkificate("AR gözlük") == "ey ar gözlük"          # augmented reality still read as before

    def test_zero_lira(self):
        assert turkificate.turkificate("Bakiyeniz 0,85 TL'nin altına düştü.") == "Bakiyeniz seksen beş kuruşun altına düştü."
        assert turkificate.turkificate("0,50 $") == "elli sent"
        assert turkificate.turkificate("0 TL") == "sıfır lira"
        assert turkificate.turkificate("1,50 TL") == "bir lira elli kuruş"


class TestDetailedLargeAndSentinel:
    def test_normalize_detailed_preserve_beyond_pua_single_codepoint_limit(self):
        # Previously chr(0xE100 + index) overflowed BMP PUA after 6,143 matches
        # and hit fullwidth digit '０' (U+FF10) at index 7,696, corrupting output.
        count = 7710
        text = " ".join("1.234" for _ in range(count)) + " ve 5 elma"
        result = TurkishNormalizer().normalize_detailed(text, ambiguity_policy="preserve")
        assert not result.complete
        assert len(result.issues) == count
        assert result.text == " ".join("1.234" for _ in range(count)) + " ve beş elma"

    def test_normalize_detailed_preserve_with_existing_pua_characters(self):
        text = "\ue000\ue100\ue001 Sürüm 1.234 ve 5 elma."
        result = TurkishNormalizer().normalize_detailed(text, ambiguity_policy="preserve")
        assert not result.complete
        assert len(result.issues) == 1
        assert result.text == "\ue000\ue100\ue001 Sürüm 1.234 ve beş elma."


class TestProtectedDatesAndDenseInputs:
    def test_interleaved_invalid_dates_ranges_and_numbers(self):
        text = "31.04.2026 10-15 29.02.2025 3,5 2025-02-29 100 15.03.2024 2/3"
        expected = (
            "31.04.2026 on tire on beş 29.02.2025 üç virgül beş "
            "2025-02-29 yüz on beş Mart iki bin yirmi dört iki bölü üç"
        )
        assert turkificate.turkificate(text) == expected

    def test_dense_protected_dates_and_ranges(self):
        parts = [f"31.04.2026 {i}-{i + 1} 2025-02-29 {i}" for i in range(1, 51)]
        out = turkificate.turkificate(" ".join(parts))
        assert out.count("31.04.2026") == 50
        assert out.count("2025-02-29") == 50
        assert "bir tire iki" in out
        assert "elli tire elli bir" in out


class TestTurkishUnicodeAndFastPathEdgeCases:
    def test_turkish_unicode_and_compound_boundaries(self):
        assert turkificate.turkificate("AR-GE ve AR-GEX ile MMLU-ProX ve Node.jsX") == (
            "ar ge ve ey ar-GEX ile em em el yu-ProX ve Node.jsX"
        )
        assert turkificate.turkificate("Garanti\t  BBVA ve Burger\nKing") == (
            "Garanti bebevea ve börgır king"
        )
        # Turkish dotted capital İ must never crash CompanyNormalizer
        assert turkificate.normalize_companies("İntel ve Google") == "İntel ve gugıl"

    def test_unicode_decimal_digits_are_still_normalized(self):
        assert turkificate.turkificate("٣ elma") == "üç elma"

    def test_custom_lexicon_introducing_digits_triggers_numeric_normalizers(self):
        tn = TurkishNormalizer(lexicon={"kod": "123"})
        assert tn.normalize("kod elma") == "yüz yirmi üç elma"

    def test_custom_normalizer_introducing_digits_in_pipeline(self):
        class InjectDigits(turkificate.Normalizer):
            name = "inject_digits"

            def apply(self, text: str) -> str:
                return text.replace("SAYI", "42")

        pipe = turkificate.Pipeline([
            InjectDigits(),
            turkificate.get_registry()["numbers"](),
        ])
        assert pipe("değer SAYI oldu") == "değer kırk iki oldu"

    def test_whitespace_punctuation_edge_cases(self):
        assert turkificate.turkificate("  a  ,  b .  c !  ") == "a, b. c!"
        assert turkificate.turkificate("\t , a\u00a0.\n") == ", a."
        assert turkificate.turkificate("   ") == ""

    def test_roman_boundary_guards(self):
        assert turkificate.turkificate("IV.") == "IV."
        assert turkificate.turkificate("I. Dünya Savaşı") == "birinci Dünya Savaşı"
        assert turkificate.turkificate("XX. YY") == "yirminci YY"


class TestASRAndITNEdgeCases:
    @pytest.mark.parametrize("spoken,written", [
        ("YÜZDE ON BEŞ", "%15"),
        ("SAAT ON SEKİZ ONDA", "SAAT 18.10'DA"),
        ("EKSİ ON DERECE", "-10 DERECE"),
        ("YİRMİNCİ YÜZYIL", "20. YÜZYIL"),
        ("Yirminci yüzyıl", "20. yüzyıl"),
        ("BİR OCAK", "1 OCAK"),
        ("artı doksan beş yüz on beş", "+90 515"),
        ("çift, sıfır beş", "005"),
        ("sıfır sıfır dört", "004"),
        ("altı, bir, dokuz, sekiz", "6, 1, 9, 8"),
        ("T L ve E F T ile A Ş", "TL ve EFT ile A Ş"),
        ("es em es ile de ne es, ne es em es", "SMS ile DNS, ne SMS"),
        ("ay di dört ve ay di üçe", "ID.4 ve ID.3'e"),
        ("Golf bir beş TSI ve bir buçuk TSI", "Golf 1.5 TSI ve 1.5 TSI"),
        ("bir nokta beş ve sıfır virgül beş", "1.5 ve 0,5"),
        ("edirne rize denizli kuyruklu a superonline nokta com nokta tr", "erd@superonline.com.tr"),
        ("altmışlı yıllar ve bin dokuz yüz seksenli yıllar", "60'lı yıllar ve 1980'li yıllar"),
        ("on sekiz on gibi ve on beş yirmi gibi", "18.10 gibi ve 15 20 gibi"),
    ])
    def test_asr_itn_edge_cases(self, spoken, written):
        assert turkificate.asr(spoken, case=False) == written

    def test_proper_noun_suffixes_and_never_split(self):
        assert turkificate.asr("ahmetle ankarada nihatın kadıköydeki abdulla nurdan", case=True) == (
            "Ahmet'le Ankara'da Nihat'ın Kadıköy'deki abdulla nurdan"
        )
        assert turkificate.asr("ahmetle ankarada nihatın kadıköydeki", case=False) == (
            "ahmet'le ankara'da nihat'ın kadıköy'deki"
        )

    def test_itn_words_merges_spans_and_confidence(self):
        from turkificate.itn import itn_words

        words = [
            {"word": "bin", "start": 0.0, "end": 0.3, "confidence": 0.9},
            {"word": "iki", "start": 0.3, "end": 0.5, "confidence": 0.7},
            {"word": "yüz", "start": 0.5, "end": 0.8, "confidence": 0.8},
            {"word": "lira", "start": 0.8, "end": 1.1, "confidence": 0.95},
        ]
        out = itn_words(words)
        assert out == [
            {"word": "1200", "start": 0.0, "end": 0.8, "confidence": 0.7},
            {"word": "lira", "start": 0.8, "end": 1.1, "confidence": 0.95},
        ]
