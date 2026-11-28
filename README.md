# M3U Local Playlist Audit

Read-only structural checker for extended M3U playlists and their local media paths. It checks the `#EXTM3U` header, `#EXTINF` syntax/pairing, allowed relative paths, and target file existence. It does not read media contents or fetch external URLs. Python 3.11+; standard library only.

## Usage

```powershell
python m3u_local_playlist_audit.py .\mix.m3u
python m3u_local_playlist_audit.py .\mix.m3u --root .\media
python -m unittest discover -s tests -v
```

Relative entries are resolved from the playlist directory and must remain under the allowed root. HTTP/other URI entries are counted but not requested. `#EXT-X-*` lines are treated as comments; this tool does not validate HLS streaming semantics. Findings report line numbers and codes only, not track names or paths.

Exit codes: `0` no local findings, `1` findings, `2` read/encoding error.

## License

MIT. See [LICENSE](LICENSE).
