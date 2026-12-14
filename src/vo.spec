# What svorm must do, one requirement per line. New behaviour starts here.
# `vo spec status src/main.vo` runs the tests that name each requirement and says where it stands.
cli The commands are `make NAME [PIECE_SIZE]`, `tracker` and `peer NAME`. They touch only data/ in the directory they run in, the three settings, the hosts they are told about, the tracker's port 18480 and a free port for each peer, both on every network interface. Errors are one line starting `error: ` on stderr, exit status 1.
    uses console, file.read("data/"), file.write("data/"), file.delete("data/"), net, clock, random, env("SWARM_ANNOUNCE_MS", "SWARM_REQUEST_TIMEOUT_MS", "SWARM_TRACKER"), serve("0.0.0.0:0", "0.0.0.0:18480")
cli/usage Any other command, a missing NAME or extra arguments print a usage text containing `usage:` to stderr, exit status 2.
    pure
cli/settings SWARM_ANNOUNCE_MS (the tracker's announce interval, default 30000) and SWARM_REQUEST_TIMEOUT_MS (how long a peer's request may wait, default 10000) are milliseconds; one that is not a positive integer is `error: NAME: must be a positive integer`, exit status 1, before anything else happens. SWARM_TRACKER is the tracker `make` writes in a swarm file, default `http://127.0.0.1:18480`; one that is not a tracker URL (files/checked) is `error: SWARM_TRACKER: ` and why, exit status 1.
    pure
files A shared file is cut into pieces, and its swarm file says which.
files/names A NAME is 1 to 64 of A-Z, a-z, 0-9, `.`, `_` and `-`, not starting with `.`.
    pure
files/piece-size A PIECE_SIZE is a power of two from 16384 to 1048576; the default is 262144.
    pure
files/swarm-file `make` writes data/NAME.swarm, a JSON object with the name, the size in bytes, the piece size, `pieces` (the lowercase hex SHA-256 of each piece; piece i is piece_size bytes from i * piece_size, the last one shorter when the size is not a multiple), the tracker (SWARM_TRACKER), and `id` (the hex SHA-256 of the raw piece hashes in order), and prints the id. It reads one piece at a time, so a file may be larger than memory; an empty or missing file is an error.
files/checked A peer refuses a swarm file that is not JSON, is for another NAME, has a bad piece size, a size that is not 1 or more, a number of hashes that does not fit the size, a hash that is not 64 lowercase hex digits, an id that does not match the hashes, or a tracker that is not a tracker URL: `http://` or `https://`, a host of letters, digits, `.` and `-`, then optionally `:PORT` with PORT 1 to 65535, then optionally a path of letters, digits and `.`, `_`, `~`, `-`, `/` that does not end in `/`.
    pure
tracker The tracker serves HTTP on port 18480 of every network interface and keeps everything in memory. A peer is known by its swarm id, the IP address it connects from and its listening port.
tracker/announce POST /announce with `{"swarm": ID, "port": P, "left": N}` records that the peer at its IP address and port P shares swarm ID and lacks N bytes, and answers 200 `{"interval_ms": SWARM_ANNOUNCE_MS, "peers": [{"ip", "port", "left"}...]}`: the other peers of the swarm, never the one announcing; when there are more than 50, 50 of them at random. With `"stopped": true` the peer is removed and `peers` is [].
tracker/invalid An announce whose body is not a JSON object, or whose swarm, port or left is missing or of the wrong type (stopped, when there, true or false), is 400; a swarm that is not 64 lowercase hex digits, a port outside 1 to 65535 or a negative left is 422.
tracker/expiry A peer that has not announced for 3 announce intervals is forgotten.
tracker/limits The tracker knows at most 100000 peers, at most 64 of them from one IP address. An announce of a new peer from an address that has 64 is 429, and one when the tracker knows 100000 is 503, after the silent peers are forgotten.
    pure
tracker/swarms GET /swarms/ID lists every peer of the swarm with its IP address and port, [] for an unknown swarm; GET /health/live is 200; any other path is 404.
wire Peers talk over TCP in frames: a 4-byte big-endian length L, then L bytes, the first the kind, the rest its payload. HELLO (0): the swarm id as 32 raw bytes and the sender's listening port (2 bytes); BITFIELD (1): one bit per piece; HAVE (2), REQUEST (3) and BUSY (5): a piece index (4 bytes); PIECE (4): the index, then the piece's bytes.
wire/frames A frame decodes back to the kind and payload it was encoded from, and a frame cut short does not decode. A length of 0 or over 5 + piece_size, an unknown kind or a payload of the wrong length for its kind closes the connection.
    pure
wire/bitfield In a BITFIELD, bit 0x80 >> (i % 8) of byte i / 8 is set when the sender has piece i; it has ceil(n / 8) bytes and the spare bits are 0.
    pure
peer A peer shares data/NAME with the other peers of its swarm, downloads what it lacks, and serves what it has.
peer/opening Both sides send HELLO, then BITFIELD, as soon as a connection opens. The first frame received must be a HELLO with this swarm's id, the second a BITFIELD; a HELLO or BITFIELD after those, or an index past the last piece, closes the connection.
    pure
peer/requests A peer keeps up to 4 requests waiting on each connection, never more, asks for each piece on one connection at a time, and starts on pieces a peer announces with HAVE. After a BUSY it does not ask that peer for that piece again for 1 second.
    pure
peer/rarest The next piece to ask a peer for is one that peer has, we lack and have asked nobody for, held by the fewest connected peers; ties are broken at random.
    pure
peer/checking A PIECE whose bytes do not match the piece's hash or length, or that answers no request, bans the sender: the connection closes, the bytes are dropped, and its address (its IP and the port in its HELLO) is never dialed again and is closed right after its HELLO when it connects, until the peer ends.
    pure
peer/addresses A peer listens on a free port of every network interface and dials the IP and port the tracker lists. It knows a peer that connects by the IP it connects from and the port in its HELLO; a peer with the same port at another IP is another peer.
    pure
peer/serving A REQUEST for a piece the peer has is answered with that PIECE, or BUSY; a REQUEST for a piece it has not announced closes the connection.
    pure
peer/timeouts A connection whose oldest request has waited SWARM_REQUEST_TIMEOUT_MS is closed, and its requests go back to be asked of other peers.
    pure
peer/storage A checked piece is written to disk before it is announced with HAVE to every connection, so that a peer killed and started again still has every piece it announced. Until the file is whole its pieces wait in data/.NAME.parts/; data/NAME is only ever the complete file.
peer/left A peer announces to the tracker how many bytes it still lacks, the short last piece counted as it is.
screen On a terminal a peer draws a live screen, at most every 250 ms and never wider or taller than the terminal: the file, its progress and a map of its pieces, the speeds and bytes moved, the tracker's last answer, and each connection with how much of the file it has.

# Not proven by vo tests; try them with two terminals, as README.md shows:
#   a peer stops within 5 seconds on SIGTERM or Ctrl-C and tells the tracker it leaves;
#   a peer finds the pieces it already has at start, checking each against its hash, and a peer that
#   has them all serves them from data/NAME;
#   a peer announces at start and every interval, and dials the peers it is told about (at most 30
#   connections), starting to download within a second;
#   a swarm whose only seeder sends each piece once completes, the peers trading the rest;
#   Ctrl-C gives the terminal back after the screen, and on a pipe or a file nothing is drawn;
#   the tracker takes a peer's IP from its connection. This waits for a vo whose http.Request carries
#   the client's address: until then every peer is 127.0.0.1 to the tracker, so svorm works on one
#   machine only.
