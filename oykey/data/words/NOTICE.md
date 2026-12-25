# Word lists

`en.txt` and `uk.txt` are adapted from the data of [wordfreq](https://github.com/rspeer/wordfreq) 3.1.1
by Robyn Speer ([10.5281/zenodo.7199437](https://doi.org/10.5281/zenodo.7199437)) and are licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), **not** under the MIT license of the code.

Changes: ordered lists without frequencies, limited to 40,000 English and 100,000 Ukrainian words made only of
letters of the language and known to a spell checker. The Hunspell dictionaries `dictionary-en` and
`dictionary-uk` ([dict_uk](https://github.com/brown-uk/dict_uk), GPL-3.0) were used only to test words;
they are not included. See `tools/make_words.py`.

wordfreq is built on [Google Books Ngrams](http://books.google.com/ngrams), the
[Leeds Internet Corpus](http://corpus.leeds.ac.uk/list.html), [Wikipedia](http://www.wikipedia.org),
[ParaCrawl](https://paracrawl.eu), [OpenSubtitles](http://www.opensubtitles.org/) through
[OPUS](http://opus.nlpl.eu/OpenSubtitles.php), and the freely available
[SUBTLEX](http://crr.ugent.be/programs-data/subtitle-frequencies) lists by Marc Brysbaert et al.

`extra-en.txt` and `extra-uk.txt` were written for this project (MIT).
