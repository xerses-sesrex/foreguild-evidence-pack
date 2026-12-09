// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

// ============================================================================
//  Foreguild — FGCF-365 accounting: reference implementation sketch
//
//  *** REFERENCE IMPLEMENTATION — UNAUDITED — NOT DEPLOYED ***
//  This code exists to show that the accounting rules of the Foreguild
//  operating plan (§2, FGCF-365) are implementable as written. It is a
//  readable sketch, not production code: no access-control hardening, no
//  upgradeability, no gas optimisation, no audit.
//
//  The three anti-wash recognition rules it enforces (plan §2 / §9):
//    R1  Settlement accounting — a fee counts toward FGCF-365 only when
//        its engagement CLOSES, never when it is funded. Money that merely
//        passes through the Treasury is not measured.
//    R2  Mandatory refund netting — every refund to a sponsor reduces the
//        recognised (or to-be-recognised) fee of that engagement, in full.
//    R3  Cancelled engagements contribute exactly zero, at every stage.
//
//  Plus the residual-risk rule from the security re-test (§5.2 of the
//  red-team report):
//    R4  Position cap hook — no entity's net position in a market whose
//        settlement references FGCF-365 may exceed 10% of that market's
//        liquidity floor.
//
//  Why: under naive "count inflows at funding" accounting, a sponsor could
//  wash FGCF by +$117,900 per Zcash-scale funding cycle at a cost of
//  $2,958 (red-team report §2). Under R1–R3 the same cycles yield
//  delta-FGCF of exactly zero, verified in three re-test rounds.
// ============================================================================

/// @notice Minimal ERC-20 surface (sDAI on Gnosis Chain is ERC-20).
interface IERC20 {
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address account) external view returns (uint256);
}

/// @notice Lifecycle of one registered selection engagement.
enum EngagementState {
    None, // not registered
    Funded, // pool escrowed, fee deposited (NOT yet recognised in FGCF)
    Closed, // assessment final / escrow released -> fee recognised
    Cancelled // contributes zero to FGCF, forever (R3)
}

/// @notice One engagement's accounting record.
struct Engagement {
    address sponsor; // who funds the pool and pays the fee
    address escrow; // the per-engagement escrow contract
    uint256 pool; // administered pool (sDAI, informational)
    uint256 feeDeposited; // service fee actually received at funding
    uint256 feeRefunded; // cumulative refunds netted against the fee (R2)
    uint256 feeRecognised; // amount counted into FGCF-365 (set once, at close)
    EngagementState state;
}

/// @title EngagementRegistry
/// @notice The registry half of the design: FGCF accounting only accepts
///         engagements that exist here, and only in the states defined by
///         the plan. Registration itself is an operator action in this
///         sketch; in the plan it is produced by the Spec/Triage pipeline.
contract EngagementRegistry {
    address public immutable operator; // Foreguild operator (sketch: single address)
    uint256 public nextId = 1;
    mapping(uint256 => Engagement) public engagements;

    event EngagementRegistered(uint256 indexed id, address indexed sponsor, address escrow, uint256 pool);
    event EngagementStateChanged(uint256 indexed id, EngagementState state);

    error NotOperator();
    error UnknownEngagement(uint256 id);

    constructor(address operator_) {
        operator = operator_;
    }

    modifier onlyOperator() {
        if (msg.sender != operator) revert NotOperator();
        _;
    }

    /// @notice Register an engagement before it is funded.
    /// @return id The engagement id used by all accounting calls.
    function registerEngagement(address sponsor, address escrow, uint256 pool)
        external
        onlyOperator
        returns (uint256 id)
    {
        id = nextId++;
        engagements[id] = Engagement({
            sponsor: sponsor,
            escrow: escrow,
            pool: pool,
            feeDeposited: 0,
            feeRefunded: 0,
            feeRecognised: 0,
            state: EngagementState.Funded
        });
        emit EngagementRegistered(id, sponsor, escrow, pool);
    }

    function getEngagement(uint256 id) external view returns (Engagement memory) {
        if (engagements[id].state == EngagementState.None) revert UnknownEngagement(id);
        return engagements[id];
    }

    /// @dev State/field mutation is restricted to the accounting contract,
    ///      wired once by the operator after deployment (see FGCFAccounting).
    address public accounting;

    function setAccounting(address accounting_) external onlyOperator {
        accounting = accounting_;
    }

    modifier onlyAccounting() {
        if (msg.sender != accounting) revert NotOperator();
        _;
    }

    function recordFeeDeposit(uint256 id, uint256 amount) external onlyAccounting {
        engagements[id].feeDeposited += amount;
    }

    function recordRefund(uint256 id, uint256 amount) external onlyAccounting {
        engagements[id].feeRefunded += amount;
    }

    function recordRecognition(uint256 id, uint256 amount) external onlyAccounting {
        engagements[id].feeRecognised = amount;
    }

    function setState(uint256 id, EngagementState state) external onlyAccounting {
        engagements[id].state = state;
        emit EngagementStateChanged(id, state);
    }
}

/// @title FGCFAccounting
/// @notice The Treasury-side accounting contract. It holds the sDAI fees and
///         maintains `fgcfRecognisedTotal` — the on-chain figure that the
///         plan's Reality.eth question (§2) asks about.
///
///         Key invariant: fgcfRecognisedTotal only ever increases at the
///         moment an engagement closes, by (feeDeposited - feeRefunded),
///         and only if the close happens inside the 365-day window.
///         Refunds after close decrease it again (R2 applies in full).
contract FGCFAccounting {
    IERC20 public immutable sdai;
    EngagementRegistry public immutable registry;

    /// @notice Gnosis block at which Foreguild launched (set at deployment).
    uint256 public immutable launchBlock;
    /// @notice Launch timestamp; the FGCF-365 window is [launch, launch+365d).
    uint256 public immutable launchTime;
    uint256 public constant WINDOW = 365 days;

    /// @notice The metric itself: total sDAI recognised under R1–R3.
    uint256 public fgcfRecognisedTotal;

    event FeeDeposited(uint256 indexed id, uint256 amount);
    event FeeRefunded(uint256 indexed id, uint256 amount, bool afterClose);
    event FeeRecognised(uint256 indexed id, uint256 amount);
    event EngagementCancelled(uint256 indexed id);

    error WrongState(uint256 id);
    error RefundExceedsFee(uint256 id);
    error OutsideWindow();

    constructor(address sdai_, address registry_, uint256 launchBlock_) {
        sdai = IERC20(sdai_);
        registry = EngagementRegistry(registry_);
        launchBlock = launchBlock_;
        launchTime = block.timestamp;
    }

    /// @notice Step 1 (funding): pull the service fee from the sponsor.
    ///         The fee is HELD here but recognised as ZERO — this is the
    ///         whole point of R1. Wash cycles die here: funding and
    ///         cancelling moves money, never the metric.
    function depositFee(uint256 id, uint256 amount) external {
        Engagement memory e = registry.getEngagement(id);
        if (e.state != EngagementState.Funded) revert WrongState(id);
        require(sdai.transferFrom(e.sponsor, address(this), amount), "transfer failed");
        registry.recordFeeDeposit(id, amount);
        emit FeeDeposited(id, amount);
    }

    /// @notice Refund part of an engagement's fee to its sponsor (R2 netting).
    ///         Before close: reduces the pending fee, so the amount that can
    ///         ever be recognised shrinks. After close: also reduces the
    ///         recognised total — netting is "in full", with no exceptions.
    function refundFee(uint256 id, uint256 amount) external {
        Engagement memory e = registry.getEngagement(id);
        if (e.state != EngagementState.Funded && e.state != EngagementState.Closed) {
            revert WrongState(id);
        }
        if (e.feeRefunded + amount > e.feeDeposited) revert RefundExceedsFee(id);
        registry.recordRefund(id, amount);
        bool afterClose = e.state == EngagementState.Closed;
        if (afterClose) {
            // The recognised amount for this engagement falls by `amount`.
            fgcfRecognisedTotal -= amount;
        }
        require(sdai.transfer(e.sponsor, amount), "transfer failed");
        emit FeeRefunded(id, amount, afterClose);
    }

    /// @notice Step 2 (close): the engagement's assessment is final and its
    ///         escrow has been released. NOW — and only now — the net fee is
    ///         recognised into FGCF-365 (R1), provided the close lands inside
    ///         the 365-day window (a fee settling after day 365 is real
    ///         revenue, but it is not FGCF-365).
    function closeEngagement(uint256 id) external {
        Engagement memory e = registry.getEngagement(id);
        if (e.state != EngagementState.Funded) revert WrongState(id);
        if (block.timestamp >= launchTime + WINDOW) revert OutsideWindow();
        uint256 net = e.feeDeposited - e.feeRefunded; // R2
        registry.recordRecognition(id, net);
        registry.setState(id, EngagementState.Closed);
        fgcfRecognisedTotal += net;
        emit FeeRecognised(id, net);
    }

    /// @notice Cancellation at any stage: the engagement contributes zero
    ///         (R3). Any fee still held is fully refundable via refundFee
    ///         before cancellation; whatever was deposited and not refunded
    ///         is simply never recognised.
    function cancelEngagement(uint256 id) external {
        Engagement memory e = registry.getEngagement(id);
        if (e.state != EngagementState.Funded) revert WrongState(id);
        registry.setState(id, EngagementState.Cancelled);
        emit EngagementCancelled(id);
    }

    /// @notice The exact figure the Reality.eth question of plan §2 refers
    ///         to: recomputable by anyone from this contract + the registry.
    function fgcf365() external view returns (uint256) {
        return fgcfRecognisedTotal;
    }
}

/// @title FGCFPositionCap
/// @notice R4 hook: markets whose settlement references FGCF-365 call
///         `checkAndUpdate` before applying a position change. An entity's
///         net position (long minus short, absolute) in any single such
///         market may not exceed 10% of that market's liquidity floor —
///         the bound that keeps the residual "genuine-fee inflation"
///         variant (red-team §3 of the re-test) loss-making in all rounds.
contract FGCFPositionCap {
    /// @notice market => entity => signed net position (in sDAI terms).
    mapping(address => mapping(address => int256)) public netPosition;

    event PositionUpdated(address indexed market, address indexed entity, int256 newNet);

    error CapExceeded(address entity, uint256 attempted, uint256 cap);

    /// @param market          The FGCF-referencing market contract.
    /// @param entity          The position holder (affiliates are the
    ///                        market's attestation problem — see report §5.2;
    ///                        this hook enforces the per-entity bound).
    /// @param delta           Signed change to the entity's net position.
    /// @param liquidityFloor  The market's liquidity floor (plan §6).
    function checkAndUpdate(address market, address entity, int256 delta, uint256 liquidityFloor) external {
        int256 updated = netPosition[market][entity] + delta;
        uint256 magnitude = updated >= 0 ? uint256(updated) : uint256(-updated);
        uint256 cap = liquidityFloor / 10; // 10% of the floor (R4)
        if (magnitude > cap) revert CapExceeded(entity, magnitude, cap);
        netPosition[market][entity] = updated;
        emit PositionUpdated(market, entity, updated);
    }
}
