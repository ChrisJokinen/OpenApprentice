# Review: Go standard-library members, knowledge model 1.5.0

- Reviewer: ChrisJokinen (maintainer)
- Date: pending
- Method: one batch in the WORK-021 pull request (Q-006, FEATURE-041): the 34
  api entities with their signatures, version states, and descriptions.
- Outcome: **pending maintainer review**.

Descriptions were drafted with AI assistance and then checked against each
member's doc comment in the Go source tree at tag `go1.27.0` (`go-doc-127`),
which every member entity cites. That check reworded five descriptions:
`iter.Seq`, `iter.Seq2`, `os.ErrNotExist`, `slices.SortFunc`, and
`sync.Once`. Signatures and version states
were drafted by a script from the Go source tree's `api/go1.N.txt` files and
are checked against the committed fixture
`tests/unit/fixtures/go-api-1.5.0.txt` by `tests/unit/test_knowledge_apis.py`.

## Scope (Q-088 to Q-091)

- The 34 members that curriculum 0.3.0's objectives name; not a full member
  inventory.
- Evidence: the `api/go1.N.txt` files at tags `go1.18`, `go1.23.0`,
  `go1.26.0`, and `go1.27.0` (`go-api-118`, `go-api-123`, `go-api-126`,
  `go-api-127`), retrieved 2026-12-20T19:28:27Z.
- No curriculum objectives and no examples. The bundled curricula are
  unchanged and still validate against their saved snapshots; against the
  current model they report these members as missing coverage.

## Signatures

Each signature is the member's declaration line from the api file, with the
`pkg <path>,` prefix and the trailing issue number removed. The api tool's
notation is kept as written:

- type parameters appear as `$0`, `$1`, and so on;
- `any` appears as `interface{}`, and `byte` as `uint8`;
- an interface type lists only its method names, such as
  `type Reader interface { Read }`;
- a constraint with a type set, such as `cmp.Ordered`, appears as
  `type Ordered interface {}`, because the api files do not record type
  sets;
- a struct type appears as `type Builder struct`, without fields.

## Version states

- **introduced**: that version's own api file adds the member.
- **available**: an earlier file adds it. When the adding release is between
  two modeled versions, the note says so, for example "Added in go1.21
  (api/go1.21.txt), which is not modeled."
- **unknown**: no api file at the tag lists it. The note names the release
  that adds it, and the state cites no evidence, as for the `maps` and `cmp`
  packages in go1.18.

## Members

| Member | Signature | Description | go1.18 | go1.23 | go1.26 | go1.27 |
| --- | --- | --- | --- | --- | --- | --- |
| `cmp.Compare` | `func Compare[$0 Ordered]($0, $0) int` | Compares two ordered values and returns -1, 0, or +1; a NaN is less than any non-NaN value and equal to another NaN. | unknown | available | available | available |
| `cmp.Less` | `func Less[$0 Ordered]($0, $0) bool` | Reports whether one ordered value is less than another; a NaN is less than any non-NaN value. | unknown | available | available | available |
| `cmp.Or` | `func Or[$0 comparable](...$0) $0` | Returns the first of its arguments that is not the zero value, or the zero value if all are. | unknown | available | available | available |
| `cmp.Ordered` | `type Ordered interface {}` | Constraint permitting any type that supports the <, <=, >=, and > operators. | unknown | available | available | available |
| `errors.As` | `func As(error, interface{}) bool` | Finds the first error in an error's tree that matches a target type and, if found, sets the target to it. | available | available | available | available |
| `errors.Is` | `func Is(error, error) bool` | Reports whether any error in an error's tree matches a target error. | available | available | available | available |
| `errors.New` | `func New(string) error` | Returns an error whose message is the given text; each call returns a distinct error. | available | available | available | available |
| `fmt.Errorf` | `func Errorf(string, ...interface{}) error` | Formats according to a format specifier and returns the result as an error, wrapping any operand given with the %w verb. | available | available | available | available |
| `fmt.Printf` | `func Printf(string, ...interface{}) (int, error)` | Formats according to a format specifier and writes to standard output. | available | available | available | available |
| `fmt.Println` | `func Println(...interface{}) (int, error)` | Formats its operands using their default formats, separated by spaces and followed by a newline, and writes to standard output. | available | available | available | available |
| `fmt.Sprintf` | `func Sprintf(string, ...interface{}) string` | Formats according to a format specifier and returns the resulting string. | available | available | available | available |
| `net/http.Handler` | `type Handler interface { ServeHTTP }` | Interface implemented by anything that responds to an HTTP request through its ServeHTTP method. | available | available | available | available |
| `io.Copy` | `func Copy(Writer, Reader) (int64, error)` | Copies from a Reader to a Writer until end of file or an error, and returns the number of bytes copied. | available | available | available | available |
| `io.Reader` | `type Reader interface { Read }` | Interface wrapping the basic Read method, which reads up to len(p) bytes into p. | available | available | available | available |
| `io.Writer` | `type Writer interface { Write }` | Interface wrapping the basic Write method, which writes len(p) bytes from p. | available | available | available | available |
| `iter.Seq` | `type Seq[$0 interface{}] func(func($0) bool)` | Iterator function type over sequences of individual values, usable with range. | unknown | introduced | available | available |
| `iter.Seq2` | `type Seq2[$0 interface{}, $1 interface{}] func(func($0, $1) bool)` | Iterator function type over sequences of pairs of values, most commonly key-value pairs, usable with range. | unknown | introduced | available | available |
| `maps.Keys` | `func Keys[$0 interface{ ~map[$1]$2 }, $1 comparable, $2 interface{}]($0) iter.Seq[$1]` | Returns an iterator over the keys of a map, in no particular order. | unknown | introduced | available | available |
| `maps.Values` | `func Values[$0 interface{ ~map[$1]$2 }, $1 comparable, $2 interface{}]($0) iter.Seq[$2]` | Returns an iterator over the values of a map, in no particular order. | unknown | introduced | available | available |
| `os.ErrNotExist` | `var ErrNotExist error` | Portable error meaning "file does not exist"; test errors returned from package os against it with errors.Is. | available | available | available | available |
| `os.Open` | `func Open(string) (*File, error)` | Opens the named file for reading. | available | available | available | available |
| `os.ReadFile` | `func ReadFile(string) ([]uint8, error)` | Reads the named file and returns its whole contents. | available | available | available | available |
| `os.WriteFile` | `func WriteFile(string, []uint8, fs.FileMode) error` | Writes data to the named file, creating it with the given permissions if necessary and truncating it otherwise. | available | available | available | available |
| `slices.All` | `func All[$0 interface{ ~[]$1 }, $1 interface{}]($0) iter.Seq2[int, $1]` | Returns an iterator over the index-value pairs of a slice, in order. | unknown | introduced | available | available |
| `slices.Index` | `func Index[$0 interface{ ~[]$1 }, $1 comparable]($0, $1) int` | Returns the index of the first occurrence of a value in a slice, or -1 if it is not present. | unknown | available | available | available |
| `slices.SortFunc` | `func SortFunc[$0 interface{ ~[]$1 }, $1 interface{}]($0, func($1, $1) int)` | Sorts a slice in ascending order as determined by a comparison function; the sort is not guaranteed to be stable. | unknown | available | available | available |
| `slices.Sorted` | `func Sorted[$0 cmp.Ordered](iter.Seq[$0]) []$0` | Collects the values of an iterator into a new slice and returns it sorted. | unknown | introduced | available | available |
| `strconv.Atoi` | `func Atoi(string) (int, error)` | Converts a decimal string to an int. | available | available | available | available |
| `strconv.Itoa` | `func Itoa(int) string` | Returns the decimal string representation of an int. | available | available | available | available |
| `strconv.ParseFloat` | `func ParseFloat(string, int) (float64, error)` | Converts a string to a floating-point number of the given bit size. | available | available | available | available |
| `strings.Builder` | `type Builder struct` | Builds a string efficiently using Write methods, minimizing memory copying. | available | available | available | available |
| `sync.Mutex` | `type Mutex struct` | Mutual exclusion lock; its zero value is an unlocked mutex. | available | available | available | available |
| `sync.Once` | `type Once struct` | Object that performs exactly one action, through its Do method. | available | available | available | available |
| `sync.WaitGroup` | `type WaitGroup struct` | Waits for a collection of goroutines or tasks to finish. | available | available | available | available |

Entity ids are `api-<package path with - for />-<member in lower case>`,
such as `api-net-http-handler`. Each row is approved, changed, or rejected in
this review. Until it is
approved, the entities are part of the model but this record is pending.
